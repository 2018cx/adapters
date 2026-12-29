"""Grade independently generated responses through the two unchanged offline paths."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from olymmath_lean.adapter import generate
from olymmath_lean.agent import WholeProofAgent
from olymmath_lean.original import run
from olymmath_lean.parity import MODEL, request_bytes


def sha(b):
    return hashlib.sha256(b).hexdigest()


def replay(body):
    record = json.loads(Path(os.environ["FROZEN_RECORD"]).read_bytes())
    assert sha(body) == record["request_sha256"]
    return record["message"]


class ReplayAgent(WholeProofAgent):
    transport = staticmethod(replay)


def main():
    import gzip

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    secret = bytes.fromhex(os.environ.pop("REPLAY_KEY"))
    shard = int(sys.argv[1])
    data = Path("replay.bin").read_bytes()
    records = json.loads(
        gzip.decompress(AESGCM(secret).decrypt(data[:12], data[12:], b"olymmath-lean"))
    )
    tasks = sorted({r["task"] for r in records})
    selected = tasks[shard :: int(sys.argv[2])]
    assert selected
    Path("scores").mkdir()
    generate(Path("tasks"), Path("lean-pinned.jsonl"), selected)
    for r in records:
        task = r["task"]
        if task not in selected:
            continue
        key = r["key"]
        root = Path("tasks") / task
        assert r["model"] == MODEL and key == f"r{r['round']}-{task}-{r['arm']}"
        assert (
            sha(request_bytes((root / "instruction.md").read_text()))
            == r["request_sha256"]
        )
        message = r.pop("message")
        assert sha(message["id"].encode()) == r["response_id_sha256"]
        f = Path("current.json").resolve()
        f.write_text(
            json.dumps({"message": message, "request_sha256": r["request_sha256"]})
        )
        os.environ["FROZEN_RECORD"] = str(f)
        out = Path("attempts") / key
        out.mkdir(parents=True)
        if r["arm"] == "direct":
            dest = out / "proof"
            run(
                task,
                dest,
                "lean-offline:verified",
                Path("lean-pinned.jsonl"),
                transport=replay,
            )
            score = int((dest / "reward.txt").read_text())
        else:
            cmd = [
                "harbor",
                "run",
                "-p",
                str(root.resolve()),
                "--agent-import-path",
                "replay167:ReplayAgent",
                "-m",
                "deepseek/" + MODEL,
                "-e",
                "docker",
                "--jobs-dir",
                str(out.resolve()),
                "--job-name",
                "job",
                "--max-retries",
                "0",
            ]
            subprocess.run(cmd, check=True, timeout=2100, capture_output=True)
            (trial,) = out.glob("job/*/result.json")
            t = json.loads(trial.read_bytes())
            assert (
                not t["exception_info"] and t["verifier_environment_mode"] == "separate"
            )
            assert t["agent_info"]["name"] == "olymmath-lean-whole-proof"
            dest = trial.parent / "agent/proof"
            assert (
                trial.parent / "artifacts/logs/artifacts/Candidate.lean"
            ).read_bytes() == (dest / "Candidate.lean").read_bytes()
            r["checksum"] = t["task_checksum"]
            score = int((trial.parent / "verifier/reward.txt").read_text())
            assert score == t["verifier_result"]["rewards"]["reward"]
        assert score in (0, 1)
        assert sha((dest / "Candidate.lean").read_bytes()) == r["answer_sha256"]
        assert sha((dest / "request.json").read_bytes()) == r["request_sha256"]
        r.update(exit=0, reward=score)
        (Path("scores") / (key + ".json")).write_text(json.dumps(r, indent=2))
        print(key, score, flush=True)


if __name__ == "__main__":
    main()

"""Paired, independent Grade-2 runs; retain receipts instead of image/answer text."""
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError

from braillebench.adapter import PIN, PREFIX, build, read
from braillebench.vision import MODEL, PROMPT, payload, transcribe

ROUND = int(os.environ["ROUND"])
SHARD = int(os.environ["SHARD"])
ROOT = Path.cwd()
SOURCE = ROOT / "source"
TASKS = ROOT / "tasks"
OUT = ROOT / "receipts"
JOBS = ROOT / "jobs"
DIRECT = ROOT / "direct"
ALL = [f"grade-2-{i}" for i in sorted(PIN["images"], key=int)]
assert len(ALL) == 44 and ROUND in (0, 1, 2, 3, 4) and SHARD in range(8)
NAMES = ALL[SHARD::8] if ROUND else [ALL[i] for i in (1, 11, 21, 31)]
assert ROUND or SHARD == 0
PLAN = ROOT / "supplement.json"
WANTED = json.loads(PLAN.read_bytes())[f"{ROUND}-{SHARD}"] if PLAN.exists() else {
    side: NAMES for side in ("original", "harbor")
}
assert all(set(w) <= set(NAMES) for w in WANTED.values())
NAMES = sorted(set(WANTED["original"]) | set(WANTED["harbor"]))
assert NAMES


def sha(b):
    return hashlib.sha256(b).hexdigest()


def data(p):
    return json.loads(p.read_bytes())


def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2))


def labels(path):
    return {"grade-2-" + str(r["id"]): r for r in map(json.loads, path.read_bytes().splitlines())
            if r["grade"] == 2}


def prepare():
    label_file = SOURCE / PREFIX / "labels.jsonl"
    label_file.parent.mkdir(parents=True, exist_ok=True)
    label_file.write_bytes(read(None, "labels.jsonl", PIN["labels_sha256"]))
    source = labels(label_file)

    def fetch(name):
        r = source[name]
        p = SOURCE / PREFIX / r["image_path"]
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(read(None, r["image_path"], PIN["images"][str(r["id"])]))

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, NAMES))
    assert build(TASKS, SOURCE, NAMES) == (len(NAMES), 0)
    for name in NAMES:
        folder = TASKS / name
        assert (folder / "instruction.md").read_text().splitlines()[0] == PROMPT
        assert {p.name for p in (folder / "environment").iterdir()} == {"Dockerfile", "image.png"}
        image = (SOURCE / PREFIX / source[name]["image_path"]).read_bytes()
        assert (folder / "environment/image.png").read_bytes() == image
        assert (folder / "tests/target.txt").read_bytes() == source[name]["ground_truth"].encode()
    save(OUT / "plan.json", dict(round=ROUND, shard=SHARD, items=NAMES, requested=WANTED, revision=PIN["commit"],
                                 model=MODEL, prompt=PROMPT, effort="medium", tools=[]))


def run():
    assert os.environ.get("OPENAI_API_KEY")
    metadata = labels(SOURCE / PREFIX / "labels.jsonl")
    paths = [SOURCE / PREFIX / metadata[n]["image_path"] for n in WANTED["original"]]
    for name in set(NAMES) - set(WANTED["harbor"]):
        (TASKS / name).rename(ROOT / name)
    cmd = ["harbor", "run", "-p", str(TASKS), "--agent-import-path", "braillebench.agent:BrailleAgent",
           "-m", "openai/" + MODEL, "-e", "docker", "--jobs-dir", str(JOBS),
           "--job-name", "g2", "-n", "2", "--max-retries", "0"]
    def original(name, path):
        try:
            transcribe(path.read_bytes(), DIRECT / name)
            print("Original completion:", name, flush=True)
        except HTTPError as e:
            print("Original HTTP error:", name, e.code, flush=True)
        except Exception as e:
            print("Original transport failure:", name, type(e).__name__, flush=True)
    with ThreadPoolExecutor(3) as workers:
        h = workers.submit(subprocess.call, cmd) if WANTED["harbor"] else None
        list(workers.map(original, WANTED["original"], paths))
        if h:
            print("Harbor exit:", h.result(), flush=True)


def audit():
    source = labels(SOURCE / PREFIX / "labels.jsonl")
    trials = {}
    for p in JOBS.glob("g2/*/result.json"):
        t = data(p)
        name = t["task_name"].split("/")[-1]
        assert name in NAMES and name not in trials
        trials[name] = (p.parent, t)
    errors = []
    ids = set()
    for name in NAMES:
        row = source[name]
        image = (SOURCE / PREFIX / row["image_path"]).read_bytes()
        expected = sha(json.dumps(payload(image)).encode())
        for side in ["original", "harbor"]:
            if name not in WANTED[side]:
                continue
            try:
                folder = DIRECT / name
                if side == "harbor":
                    trial, result = trials[name]
                    assert result.get("exception_info") is None
                    assert result["verifier_environment_mode"] == "separate"
                    folder = trial / "agent/vision"
                req = data(folder / "request.json")
                resp = data(folder / "response.json")
                answer = (folder / "answer.txt").read_bytes()
                assert req["image_sha256"] == sha(image) and req["input_sha256"] == expected
                assert resp["model"] == req["model"] == MODEL and resp["status"] == "completed"
                assert resp["id"] not in ids
                ids.add(resp["id"])
                assert not resp.get("tools") and all(it["type"] in ("message","reasoning") for it in resp["output"])
                assert resp["reasoning"]["effort"] == "medium"
                raw = "".join(part["text"] for it in resp["output"] if it["type"]=="message"
                              for part in it["content"] if part["type"]=="output_text")
                assert raw.strip().encode() == answer
                score = int(answer == row["ground_truth"].encode())
                receipt = dict(round=ROUND, shard=SHARD, task=name, side=side, model=MODEL,
                               effort="medium", tools=[], image_sha=sha(image), input_sha=expected,
                               output_sha=sha(answer), response_id_hash=sha(resp["id"].encode()),
                               exact=score, usage=resp["usage"], created_at=resp["created_at"])
                if side == "harbor":
                    assert (trial / "artifacts/logs/artifacts/answer.txt").read_bytes() == answer
                    assert score == result["verifier_result"]["rewards"]["reward"]
                    assert score == float((trial / "verifier/reward.txt").read_bytes())
                    receipt.update(trial=result["trial_name"], verifier="separate", checksum=result["task_checksum"])
                    receipt["native_result"] = {key: result.get(key) for key in (
                        "task_name", "trial_name", "started_at", "finished_at", "verifier_environment_mode",
                        "verifier_result", "exception_info", "task_checksum")}
                receipt["transcription"] = answer.decode()
                assert os.environ.get("OPENAI_API_KEY") is None
                save(OUT / side / (name + ".json"), receipt)
            except Exception as e:
                err = dict(side=side, task=name, error=type(e).__name__, line=e.__traceback__.tb_lineno)
                if side=="harbor" and name in trials:
                    err["harbor_error"]=(trials[name][1].get("exception_info") or {}).get("exception_type")
                errors.append(err)
    save(OUT / "errors.json", errors)
    print("Validation errors:", errors)
    assert not errors


if __name__ == "__main__":
    {"prepare": prepare, "run": run, "audit": audit}[sys.argv[1]]()

"""Isolated OlymMATH Lean pairs. No credentials or answer text in exported records."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time

from olymmath_lean.parity import PARITY_IDS, request_bytes, MODEL

work = Path.cwd()
cfg = json.loads((work / "batch167.json").read_text())
shard = int(os.environ["SHARD"])
records = work / "receipts"
records.mkdir(exist_ok=True)
source = work / "pinned.jsonl"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run_one(item, arm):
    rnd, task = item["round"], item["task"]
    assert rnd in [1, 2] and task in PARITY_IDS
    key = f"r{rnd}-{task}-{arm}"
    out = work / "attempts" / key
    out.mkdir(parents=True, exist_ok=False)
    record = dict(key=key, arm=arm, round=rnd, task=task, start=time.time(), reward=None)
    root = work / "tasks" / task
    ref = request_bytes((root / "instruction.md").read_text())
    if arm == "direct":
        dest = out / "proof"
        cmd = [sys.executable, "upstream/harbor_lean/run.py", "--source", str(source),
               "--task", task, "--live", "--output", str(dest)]
    else:
        cmd = ["harbor","run","-p",str(root),"--agent-import-path","olymmath_lean.agent:WholeProofAgent",
               "-m","bedrock/"+MODEL,"-e","docker","--jobs-dir",str(out),"--job-name","harbor","--max-retries","0"]
    try:
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=2800)
        record["exit"] = result.returncode
        if arm == "harbor":
            trial_path, = out.glob("harbor/*/result.json")
            trial = json.loads(trial_path.read_bytes())
            dest = trial_path.parent / "agent/proof"
            record["checksum"] = trial["task_checksum"]
            record["exception"] = (trial.get("exception_info") or {}).get("exception_type")
        if not (dest / "receipt.json").exists():
            import re
            msg = result.stderr + result.stdout
            if arm == "harbor":
                msg += str(trial.get("exception_info")).encode()
            record["diagnostic"] = [x.decode() for x in re.findall(rb"HTTP Error [0-9]{3}|Unexpected model snapshot|TimeoutError|Incomplete API transaction|URLError|No final message", msg)[:3]]
            raise RuntimeError("no receipt")
        r = json.loads((dest / "receipt.json").read_bytes())
        record.update({k:r.get(k) for k in ("usage","model","request_sha256","response_id_sha256","answer_sha256","status")})
        assert (dest / "request.json").read_bytes()==ref and digest(ref)==record["request_sha256"]
        ans = (dest / "Candidate.lean").read_bytes()
        assert digest(ans)==record["answer_sha256"]
        if arm == "harbor":
            assert trial["exception_info"] is None and trial["verifier_environment_mode"]=="separate"
            assert (trial_path.parent/"artifacts/logs/artifacts/Candidate.lean").read_bytes()==ans
            assert trial["agent_info"]["name"]=="olymmath-lean-whole-proof"
            score = int((trial_path.parent/"verifier/reward.txt").read_text().strip())
            assert trial["verifier_result"]["rewards"]["reward"]==score
        else:
            score = int((dest/"reward.txt").read_text().strip())
        assert result.returncode==0 and score in (0,1)
        record["reward"]=score
    except Exception as error:
        record["failure"]=type(error).__name__
    record["end"]=time.time()
    (records / f"{key}.json").write_text(json.dumps(record,indent=2)+"\n")
    print(key,record.get("reward"),record.get("diagnostic"),(record.get("usage") or {}).get("output_tokens"),flush=True)
    return record


def main():
    assert os.environ.get("AWS_BEARER_TOKEN_BEDROCK")
    pairs = cfg["groups"][shard]
    errors = 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        for pair in pairs:
            futures=[pool.submit(run_one,pair,arm) for arm in pair["arms"]]
            rows=[task.result() for task in futures]
            errors+=sum(row["reward"] is None for row in rows)
            if any("HTTP Error 40" in str(r.get("diagnostic")) for r in rows) or errors>=2:
                break
    if errors: raise SystemExit(1)


if __name__=="__main__":
    main()

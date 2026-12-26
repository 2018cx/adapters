"""One paired blind pilot. Publish hashes and aggregate metrics only."""
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError

from braillebench.adapter import PIN, read, rows
from braillebench.vision import MODEL, PROMPT, payload, transcribe

base = Path.cwd()
work = base / "work"
task = "grade-2-5"
photo = work / "tasks" / task / "environment/image.png"
sha = lambda b: hashlib.sha256(b).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def prepare():
    work.mkdir(exist_ok=True)
    assert set(p.name for p in photo.parent.iterdir()) == {"image.png", "Dockerfile"}
    row = rows(None)[task]
    image = read(None, row["image_path"], PIN["images"][str(row["id"])])
    assert photo.read_bytes() == image
    (work / "source.png").write_bytes(image)
    (work / "ref.txt").write_bytes(row["ground_truth"].encode())
    req = payload(image)
    assert req["model"] == MODEL and not req["tools"] and len(req["input"]) == 1
    assert len(req["input"][0]["content"]) == 2
    assert req["input"][0]["content"][0] == {"type":"input_text","text":PROMPT}
    print("Pinned image", sha(image))


def direct():
    assert os.getenv("OPENAI_API_KEY"), "Missing repository API secret"
    try:
        transcribe((work / "source.png").read_bytes(), work / "direct")
    except HTTPError as e:
        info = json.load(e).get("error", {})
        print("OpenAI HTTP:", e.code, info.get("code"), info.get("type"))
        raise SystemExit(1)


def check():
    trial, = (work / "jobs").glob("*/*/result.json")
    res = load(trial)
    assert res.get("exception_info") is None, (res.get("exception_info") or {}).get("exception_type")
    assert res["verifier_environment_mode"] == "separate"
    assert res["task_name"] == "braillebench/" + task
    reference = (work / "ref.txt").read_bytes()
    results = {}
    for side, folder in [("original",work / "direct"),("harbor",trial.parent / "agent/vision")]:
        req, resp = load(folder / "request.json"), load(folder / "response.json")
        assert resp["model"] == MODEL and resp["status"] == "completed"
        assert not resp.get("tools") and all(x["type"] in ("reasoning","message") for x in resp["output"])
        answer = (folder / "answer.txt").read_bytes()
        assert req["image_sha256"] == sha(photo.read_bytes())
        score = int(reference == answer)
        if side=="harbor":
            assert res["verifier_result"]["rewards"]["reward"] == score
            assert (trial.parent / "artifacts/logs/artifacts/answer.txt").read_bytes() == answer
        results[side] = dict(**req, response_id_hash=sha(resp["id"].encode()), answer_sha=sha(answer), exact=score)
    assert results["original"]["input_sha256"] == results["harbor"]["input_sha256"]
    assert results["original"]["response_id_hash"] != results["harbor"]["response_id_hash"]
    receipt = json.dumps(dict(task=task, model=MODEL, results=results),indent=2)
    print(receipt)
    (base / "pilot.json").write_text(receipt)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
        print("### Paired smoke test (one photo, no tools)\n```json\n"+receipt+"\n```",file=f)


if __name__ == "__main__":
    {"prepare":prepare, "direct":direct, "check":check}[sys.argv[1]]()

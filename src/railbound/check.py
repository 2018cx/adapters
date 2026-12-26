import json
import hashlib
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from runpy import run_path

root = Path(sys.argv[1])
tasks = sorted(root.glob("eh-*"))
if len(tasks) != int(sys.argv[2]):
    raise ValueError("unexpected count")
rows = []
for task in tasks:
    tests = task / "tests"
    sys.path.insert(0, str(tests))
    fn = run_path(str(tests / "grade.py"))["grade"]
    sys.path.pop(0)
    assert (
        tomllib.loads((task / "task.toml").read_text())["task"]["name"]
        == "railbound/" + task.name
    )
    assert sorted(p.name for p in (task / "environment").iterdir()) == [
        "Dockerfile",
        "board.png",
    ]
    assert (task / "environment/board.png").read_bytes().startswith(b"\x89PNG")
    row = {
        "task": task.name,
        "prompt_sha256": hashlib.sha256(
            (task / "instruction.md").read_bytes()
        ).hexdigest(),
    }
    with TemporaryDirectory() as d:
        logs = Path(d)
        answer = logs / "answer.txt"
        for kind, value in [
            ("oracle", (task / "solution/answer.json").read_bytes()),
            ("empty", b""),
            ("bad", b"not json"),
        ]:
            answer.write_bytes(value)
            fn(answer, logs)
            row[kind] = json.loads((logs / "verdict.json").read_bytes())
            assert (logs / "reward.txt").read_text() == str(int(kind == "oracle")), row
    rows.append(row)
Path(str(root) + "-checks.json").write_text(json.dumps(rows, indent=2))
print(len(rows), "oracle, empty and malformed checks passed")

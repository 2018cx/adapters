"""CPU-only offline check; does not claim a Harbor runtime or model parity run."""
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import collections
import json
from pathlib import Path
import stat
import sys
import tomllib

from olymmath.adapter import OlymMathAdapter


def score(task_dir: str) -> tuple[int, int, int]:
    task = Path(task_dir)
    tests = task / "tests"
    sys.path.insert(0, str(tests))
    try:
        spec = importlib.util.spec_from_file_location("grade", tests / "grade.py")
        grade = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(grade)
        gold = json.loads((tests / "answer.json").read_text(encoding="utf-8"))["answer"]
        oracle = grade.grade((task / "solution/oracle.txt").read_text(encoding="utf-8"), gold)
        blank = grade.grade("", gold)
        suppresses_earlier_answer = grade.grade("\\boxed{314159265358979323846264338327950288419716939937510} " + (task / "solution/oracle.txt").read_text(encoding="utf-8"), gold)
        return oracle, blank, suppresses_earlier_answer
    finally:
        sys.path.pop(0)
        sys.modules.pop("upstream_helpers", None)


def main() -> None:
    upstream, full_root, parity_root = map(Path, sys.argv[1:])
    adapter = OlymMathAdapter(full_root, upstream)
    names = set()
    scoped_rows = [row for row in adapter.rows if (full_root / row.task_id / "task.toml").is_file()]
    assert len(scoped_rows) == 40
    for row in scoped_rows:
        p = full_root / row.task_id
        config = tomllib.loads((p / "task.toml").read_text(encoding="utf-8"))
        name = config["task"]["name"]
        assert name not in names and name == f"olymmath/{row.task_id}"
        names.add(name)
        assert len(config["task"]["authors"]) == 8
        assert config["verifier"]["environment_mode"] == "separate"
        assert config["verifier"]["environment"]["network_mode"] == "no-network"
        assert sorted(f.name for f in (p / "environment").iterdir()) == ["Dockerfile"]
        assert adapter.prompts["PROMPT_EN" if row.split.startswith("EN") else "PROMPT_CN"] + row.problem in (p / "instruction.md").read_text(encoding="utf-8")
        bundled_gold = json.loads((p / "tests/answer.json").read_text(encoding="utf-8"))
        assert bundled_gold == {"answer": row.answer}
        for rel in ("tests/test.sh", "solution/solve.sh"):
            assert (p / rel).stat().st_mode & stat.S_IXUSR
    parity = collections.Counter()
    for p in parity_root.glob("*/task.toml"):
        assert p.read_bytes() == (full_root / p.parent.name / "task.toml").read_bytes()
        parity[tomllib.loads(p.read_text(encoding="utf-8"))["metadata"]["split"]] += 1
    assert parity == dict.fromkeys(("EN-EASY", "EN-HARD", "ZH-EASY", "ZH-HARD"), 10)
    with ProcessPoolExecutor(max_workers=8) as pool:
        out = list(pool.map(score, [str(full_root / row.task_id) for row in scoped_rows], chunksize=12))
    totals = [sum(group) for group in zip(*out)]
    print(json.dumps({"task_names": len(names), "parity_split_counts": parity, "oracle_accepted": totals[0], "blank_rejected": len(out)-totals[1], "final_box_controls_accepted": totals[2]}))
    assert totals == [40, 0, 40]


if __name__ == "__main__":
    main()

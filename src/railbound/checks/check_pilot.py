"""Replay the supplementary medium-effort blocks without calling a model."""

import argparse
import hashlib
import json
from pathlib import Path

from models import ModelConfig, create_provider, image_part
from positive import select
from progress import run
from prompts import initial_prompt
from validator import validate

from railbound.protocol import model_prompt


def read(path):
    return json.loads(path.read_bytes())


def check(root, dataset, upstream, *, group="hard"):
    filename = "spread.json" if group == "spread" else "medium.json"
    config = ModelConfig.load(Path(__file__).with_name(filename))
    provider = create_provider(config)
    ids, rows = set(), []
    original, packaged = [], []
    control = group != "hard"
    if control:
        levels = upstream / "levels/extended/easy"
        tasks = select(levels, group)
        if group == "spread":
            # Neither runner obtained an answer for E-CF0053. The repeat hit HTTP 429.
            batches = [("round-1", [t for t in tasks if t != "e-cf0053"])]
        else:
            batches = [("round-1", tasks), ("round-2", tasks)]
    else:
        levels = upstream / "levels/extended-hard/hard"
        tasks = [f"eh-{i:04d}" for i in range(1, 201, 10)]
        batches = [(f"block-{i}", tasks[i : i + 5]) for i in (0, 5, 10)]
    seen = set()
    try:
        for name, expected in batches:
            block = root / name
            seen.add(name)
            if group == "spread":
                # The interrupted workflow never reached its summary step.
                records = [{"task": slug} for slug in expected]
            else:
                records = read(block / "verified.json")
            assert [r["task"] for r in records] == expected
            for record in records:
                slug = record["task"]
                task = dataset / slug
                source = levels / (slug.upper() + ".json")
                level = read(source)
                fixture = task / "tests/level.json"
                assert level == read(fixture)
                prompt = model_prompt((task / "instruction.md").read_bytes().decode())
                assert prompt == initial_prompt(level, mode="image_rules")
                # Replaying a request requires its original PNG bytes (platform fonts vary).
                board = task / "environment/board.png"
                if control:
                    board = root / "boards" / slug / "board.png"
                parts = [{"type": "text", "text": prompt}, image_part(board)]
                request = provider.build_request([{"role": "user", "content": parts}])
                digest = hashlib.sha256(json.dumps(request, sort_keys=True).encode())
                if group != "spread":
                    assert digest.hexdigest() == record["sha256"]
                (agent,) = (block / "jobs").glob(f"*/{slug}__*/agent/receipt.json")
                scores = {}
                for arm, path in [
                    ("native", block / "native" / slug / "receipt.json"),
                    ("harbor", agent),
                ]:
                    entry = read(path)
                    assert entry["id"] and entry["id"] not in ids
                    ids.add(entry["id"])
                    assert entry["model"] == config.api_model
                    assert entry["request_sha256"] == digest.hexdigest()
                    assert entry["finish"] == "stop" and entry["text"].strip()
                    usage = entry["usage"]
                    assert min(usage["prompt_tokens"], usage["completion_tokens"]) > 0
                    result = validate(level, entry["text"])
                    original.append([str(source), entry["text"]])
                    packaged.append([str(fixture), entry["text"]])
                    assert result["error_type"] not in (
                        "resource_limit",
                        "invalid_level",
                    )
                    score = int(result["success"])
                    if group != "spread":
                        assert score == record[arm]
                    if arm == "harbor":
                        logs = agent.parents[1] / "verifier"
                        assert float((logs / "reward.txt").read_text()) == score
                        assert read(logs / "verdict.json") == {
                            k: result[k] for k in ("success", "error_type")
                        }
                    scores[arm] = result["error_type"] or "success"
                rows.append({"batch": name, "task": slug, **scores})
            if not control and any(r["native"] or r["harbor"] for r in records):
                break
        if control:
            seen.add("boards")
        assert {p.name for p in root.iterdir() if p.is_dir()} == seen
        assert len(ids) == len(list(root.rglob("receipt.json"))) == 2 * len(rows)
        for i, row in enumerate(rows):
            tests = dataset / row["task"] / "tests"
            pair = slice(i * 2, i * 2 + 2)
            a = run(upstream, original[pair])
            b = run(tests, packaged[pair])
            assert a == b, row["task"]
        return rows
    finally:
        provider.close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact", type=Path)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("upstream", type=Path)
    parser.add_argument(
        "--group", choices=("hard", "control", "spread"), default="hard"
    )
    args = parser.parse_args()
    results = check(args.artifact, args.dataset, args.upstream, group=args.group)
    print(json.dumps(results, indent=2))

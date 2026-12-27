"""Offline replay of the fixed twenty-board Bedrock diagnostic."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

from models import ModelConfig, create_provider, image_part
from paired20 import EXPECTED, build
from progress import run
from prompts import initial_prompt
from railbound.protocol import model_prompt


def read(path):
    return json.loads(path.read_bytes())


def replay(root, upstream, out, config):
    build(upstream, out)
    cfg = ModelConfig.load(config)
    assert cfg.api_model == "openai.gpt-5.4-2026-03-05"
    assert cfg.base_url == "https://bedrock-mantle.us-east-1.api.aws/openai/v1"
    assert cfg.parameters == {
        "reasoning_effort": "medium",
        "max_completion_tokens": 30000,
    }
    provider = create_provider(cfg)
    ids, rows = set(), []
    tokens = Counter()
    assert sorted(p.parent.name for p in root.glob("boards/*/board.png")) == sorted(
        EXPECTED
    )
    for i, slug in enumerate(EXPECTED):
        part = "first" if i < 5 else "rest"
        tests = out / part / slug / "tests"
        level = upstream / "levels/extended/easy" / (slug.upper() + ".json")
        assert read(level) == read(tests / "level.json")
        text = model_prompt((tests.parent / "instruction.md").read_bytes().decode())
        assert text == initial_prompt(read(level), mode="image_rules")
        png = root / "boards" / slug / "board.png"
        prompt = [{"type": "text", "text": text}, image_part(png)]
        request = provider.build_request([{"role": "user", "content": prompt}])
        digest = hashlib.sha256(
            json.dumps(request, sort_keys=True).encode()
        ).hexdigest()
        block = root / part
        (h,) = (block / "jobs").glob(f"*/{slug}__*/agent/receipt.json")
        logs = h.parents[1] / "verifier"
        pair = [read(block / "native" / slug / "receipt.json"), read(h)]
        for r in pair:
            assert r["request_sha256"] == digest and r["model"] == cfg.api_model
            assert r["id"] and r["id"] not in ids
            ids.add(r["id"])
            u = r["usage"]
            assert u["prompt_tokens"] > 0 and 0 < u["completion_tokens"] <= 30000
            for k in ("prompt_tokens", "completion_tokens"):
                tokens[k] += u[k]
            if r["finish"] == "length":
                assert u["completion_tokens"] == 30000
            else:
                assert r["finish"] == "stop" and r["text"].strip()
        a = run(upstream, [[str(level), r["text"]] for r in pair])
        b = run(tests, [[str(tests / "level.json"), r["text"]] for r in pair])
        assert a == b
        if pair[1]["finish"] == "stop":
            assert float((logs / "reward.txt").read_text()) == int(b[1]["success"])
            assert read(logs / "verdict.json") == {
                "success": b[1]["success"],
                "error_type": b[1]["error"],
            }
        else:
            assert not (logs / "reward.txt").exists()
        outcomes = [
            "length" if r["finish"] == "length" else (v["error"] or "success")
            for r, v in zip(pair, a)
        ]
        rows.append([slug, *outcomes])
    provider.close()
    assert len(ids) == len(list(root.rglob("receipt.json"))) == 40
    print("Total tokens:", tokens)
    print(
        "USD without cache savings:",
        (tokens["prompt_tokens"] * 2.75 + tokens["completion_tokens"] * 16.5) / 1e6,
    )
    print(
        "Matched outcome table:",
        Counter((a == "success", b == "success") for _, a, b in rows),
    )
    for j in [1, 2]:
        print("native" if j == 1 else "harbor", Counter(r[j] for r in rows))
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    p = argparse.ArgumentParser()
    p.add_argument("receipts", type=Path)
    p.add_argument("upstream", type=Path)
    p.add_argument("config", type=Path)
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        print(
            json.dumps(
                replay(args.receipts, args.upstream.resolve(), Path(tmp), args.config)
            )
        )

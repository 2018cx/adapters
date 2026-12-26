"""Run from the repo root with upstream and src/railbound/src on PYTHONPATH."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchmark import RunOptions, run_level
from models import ModelConfig, create_provider
from railbound.receipt import save_receipt
from validator import validate

config = ModelConfig.load(os.environ["RAILBOUND_CONFIG"])
mode, batch = sys.argv[1:]
ids = sorted(p.name for p in (Path("tasks") / batch).glob("eh-*"))
assert len(ids) == {"pilot": 1, "rest": 19, "all": 20}[batch]
out = Path("results") / os.environ["RUN_LABEL"]


def read(p):
    return json.loads(p.read_bytes())


def native(slug):
    directory = out / "native" / slug
    provider = create_provider(config)
    call = provider.complete
    sent = False

    def once(messages):
        nonlocal sent
        if sent:
            raise SystemExit("Unexpected repeat")
        sent = True
        try:
            response = call(messages)
            save_receipt(response, directory / "receipt.json")
            if response.finish_reason != "stop" or not response.text.strip():
                raise SystemExit("Incomplete response")
            return response
        except Exception as exc:
            raise SystemExit(
                f"{type(exc).__name__} status={getattr(exc, 'status_code', None)}"
            ) from None

    provider.complete = once
    try:
        level = read(
            Path("upstream/levels/extended-hard/hard") / (slug.upper() + ".json")
        )
        result = run_level(provider, level, directory, RunOptions(rounds=1))
        assert result["status"] in ("success", "exhausted")
    finally:
        provider.close()


def verify(slug):
    native_dir = out / "native" / slug
    (path,) = (out / "jobs").glob(f"*/{slug}__*/agent/receipt.json")
    a, b = read(native_dir / "receipt.json"), read(path)
    assert a["request_sha256"] == b["request_sha256"], slug
    assert a["id"] and b["id"] and a["id"] != b["id"]
    assert a["model"] == b["model"] == config.api_model
    assert a["finish"] == b["finish"] == "stop"
    level = read(Path("upstream/levels/extended-hard/hard") / (slug.upper() + ".json"))
    scores = [int(validate(level, rec["text"])["success"]) for rec in (a, b)]
    original = read(native_dir / (slug.upper() + ".json"))
    assert scores[0] == int(original["status"] == "success")
    assert scores[1] == float((path.parents[1] / "verifier/reward.txt").read_text())
    return dict(
        task=slug, native=scores[0], harbor=scores[1], sha256=a["request_sha256"]
    )


if mode == "native":
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(native, ids))
elif mode == "verify":
    rows = [verify(slug) for slug in ids]
    (out / "verified.json").write_text(json.dumps(rows, indent=2))
    print(
        "Matched and replayed:",
        len(rows),
        {k: sum(x[k] for x in rows) for k in ("native", "harbor")},
    )
else:
    raise ValueError(mode)

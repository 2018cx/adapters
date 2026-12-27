import hashlib
import json
from pathlib import Path


def sample(src):
    def rank(p):
        d = json.loads(p.read_bytes())
        a = d["board"]
        return d["tracks"] + d["semaphores"], len(a) * len(a[0]), p.stem

    def key(p):
        return hashlib.sha256(("railbound-aws20-v1:" + p.stem).encode()).digest()

    levels = sorted((src / "levels/extended/easy").glob("*.json"), key=rank)
    assert len(levels) == 598
    old = set(levels[:5] + [levels[598 * q // 10] for q in (1, 3, 5, 7, 9)])
    groups = []
    for i in range(5):
        available = set(levels[598 * i // 5 : 598 * (i + 1) // 5]) - old
        groups.append(sorted(available, key=key)[:4])
    boards = [p.stem.lower() for row in zip(*groups) for p in row]
    assert len(set(boards)) == 20
    return boards

EXPECTED = ["e-sm0003","e-it022018","e-se0001","e-rt20048","e-hn07","e-sm0015","e-sa0104","e-ct0219","e-rt10057","e-rt0544","e-se0167","e-sb0104","e-ct0141","e-cf0101","e-lg0119","e-it015014","e-sb0110","e-ct0126","e-se0056","e-ms0026"]
# Fixed design: no substitution, no score-dependent stopping, no automatic retries.
# Both arms must include successes and failures, with a gap of at most 2/20.
# Require all request hashes and paired replays to match. No equivalence claim.


def build(src, out):
    from railbound.adapter import CONFIG, generate, upstream_modules
    assert sample(src) == EXPECTED
    with upstream_modules(src):
        for i, slug in enumerate(EXPECTED):
            batch = "first" if i < 5 else "rest"
            folder = out / batch / slug
            folder.parent.mkdir(parents=True, exist_ok=True)
            generate(src, folder, slug, CONFIG.replace("{slug}", slug),
                     False, split="extended/easy")


def run(batch):
    import os
    import subprocess
    from concurrent.futures import ThreadPoolExecutor
    from paired import ModelConfig, native
    from models import create_provider
    cfg = ModelConfig.load(os.environ["RAILBOUND_CONFIG"])
    assert cfg.provider == "openai_compatible" and not cfg.stream
    assert cfg.api_model == "openai.gpt-5.4-2026-03-05"
    assert cfg.api_key_env == "AWS_BEARER_TOKEN_BEDROCK"
    assert cfg.parameters == dict(reasoning_effort="medium", max_completion_tokens=30000)
    assert create_provider(cfg)._chat_transport()[0] == "https://bedrock-mantle.us-east-1.api.aws/openai/v1/chat/completions"
    src = Path("upstream")
    assert sample(src) == EXPECTED
    slugs = EXPECTED[:5] if batch == "first" else EXPECTED[5:]
    task_root = Path("tasks") / batch
    assert sorted(p.name for p in task_root.iterdir()) == sorted(slugs)
    out = Path("results") / batch
    assert not out.exists()
    if batch == "rest":
        receipts = list(Path("results/first").rglob("receipt.json"))
        assert len(receipts) == 10
        usage = [json.loads(f.read_bytes())["usage"] for f in receipts]
        costs = sum(u["prompt_tokens"] * 2.75 + u["completion_tokens"] * 16.50 for u in usage)
        # Count uncached input, reserve 12K input tokens per remaining board response.
        assert costs + 30 * (12000 * 2.75 + 30000 * 16.50) <= 20000000, "budget stop"
    with ThreadPoolExecutor(6) as pool:
        calls = [pool.submit(native, slug, cfg, out, src / "levels/extended/easy") for slug in slugs]
        result = subprocess.run([
            "harbor", "run", "-p", str(task_root.resolve()),
            "--agent-import-path", "railbound.agent:RailboundAgent",
            "-m", "openai/" + cfg.api_model, "-e", "docker", "-n", "6",
            "--agent-timeout-multiplier", "2.2",
            "--jobs-dir", str((out / "jobs").resolve()), "--max-retries", "0",
        ])
        for f in calls:
            try:
                f.result()
            except SystemExit as error:
                if str(error) != "Incomplete response":
                    raise
        print("Harbor return code", result.returncode)
    receipts = list(out.rglob("receipt.json"))
    assert len(receipts) == 2 * len(slugs)
    for slug in slugs:
        h, = (out / "jobs").glob(f"*/{slug}__*/agent/receipt.json")
        a,b = [json.loads(p.read_bytes()) for p in (out / "native" / slug / "receipt.json",h)]
        assert a["id"] != b["id"] and a["model"] == b["model"] == cfg.api_model
        assert a["request_sha256"] == b["request_sha256"]
        assert all(z["finish"] in ("stop","length") for z in (a,b))
        if b["finish"] == "stop":
            assert (h.parents[1] / "verifier/reward.txt").is_file()


if __name__ == "__main__":
    import sys
    assert __debug__
    if sys.argv[1] == "build":
        build(Path("upstream").resolve(), Path("tasks"))
    elif sys.argv[1] in ("first","rest"):
        run(sys.argv[1])
    else:
        raise ValueError(sys.argv)

"""Generate five upstream Easy controls, outside the Hard200 dataset."""

import json
import subprocess
from pathlib import Path

from railbound.adapter import CONFIG, REV, generate, upstream_modules


def select(levels):
    def key(path):
        level = json.loads(path.read_bytes())
        board = level["board"]
        return (
            level["tracks"] + level["semaphores"],
            len(board) * len(board[0]),
            path.stem,
        )

    selected = sorted(levels.glob("*.json"), key=key)[:5]
    ids = sorted(p.stem.lower() for p in selected)
    if ids != ["e-bf0013", "e-sm0001", "e-sm0006", "e-sm0009", "e-sm0014"]:
        raise ValueError(f"Unexpected positive controls: {ids}")
    return ids


def build(src, out):
    out.mkdir(parents=True, exist_ok=False)
    with upstream_modules(src):
        for slug in select(src / "levels/extended/easy"):
            generate(
                src,
                out / slug,
                slug,
                CONFIG.replace("{slug}", slug),
                False,
                split="extended/easy",
            )


if __name__ == "__main__":
    src = Path("upstream").resolve()
    if (
        subprocess.check_output(
            ["git", "-C", str(src), "rev-parse", "HEAD"], text=True
        ).strip()
        != REV
    ):
        raise ValueError(f"Expected upstream {REV}")
    build(src, Path("tasks/control"))

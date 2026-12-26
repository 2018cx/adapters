import argparse
import shutil
import sys
from pathlib import Path
from .adapter import generate, CONFIG


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("Railbound_Bench"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--split", choices=["full", "parity"], default="full")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--task-ids", nargs="+")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    src = args.source.resolve()
    sys.path.insert(0, str(src))
    ids = [f"eh-{i:04d}" for i in range(1, 201, 10 if args.split == "parity" else 1)]
    if args.task_ids:
        wanted = {v.lower() for item in args.task_ids for v in item.split(",")}
        if wanted - set(ids):
            parser.error("Unknown task IDs for this split")
        ids = [v for v in ids if v in wanted]
    if args.limit is not None and args.limit < 1:
        parser.error("limit must be positive")
    for slug in ids[:args.limit]:
        out = args.output_dir / slug
        if out.exists():
            if not args.overwrite:
                raise FileExistsError(out)
            if out.is_symlink() or not (out / "task.toml").read_text().startswith(CONFIG.replace("{slug}", slug)):
                raise ValueError(f"Not a generated task: {out}")
            shutil.rmtree(out)
        generate(src, out, slug)


if __name__ == "__main__":
    main()

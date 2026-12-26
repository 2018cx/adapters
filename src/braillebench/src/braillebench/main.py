"""Generate real-image transcription tasks, using public upstream data."""
import argparse
from pathlib import Path
from braillebench.adapter import build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("datasets/braillebench"))
    parser.add_argument("--upstream-dir", type=Path, help="Local pinned upstream checkout")
    parser.add_argument("--split", choices=["grade-2", "parity"], default="grade-2")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--task-ids", nargs="+")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        made, skipped = build(args.output_dir, args.upstream_dir, args.task_ids, args.limit, args.overwrite)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"BrailleBench {args.split}: {made} generated, {skipped} skipped")


if __name__ == "__main__":
    main()

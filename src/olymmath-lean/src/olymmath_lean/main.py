"""Generate OlymMATH-LEAN tasks for Harbor."""

import argparse
from pathlib import Path

from .adapter import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path, default=Path("datasets/olymmath-lean")
    )
    parser.add_argument("--source", type=Path, help="Pinned OlymMATH-LEAN.jsonl file")
    parser.add_argument(
        "--split", choices=["verified-76", "parity"], default="verified-76"
    )
    parser.add_argument("--task-ids", nargs="+")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        made, skipped = generate(
            args.output_dir, args.source, args.task_ids, args.limit, args.overwrite
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"OlymMATH-LEAN: {made} generated, {skipped} skipped")


if __name__ == "__main__":
    main()

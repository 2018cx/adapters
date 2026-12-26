"""Recompute upstream OCR metrics on saved predictions, without model calls."""
import argparse
import hashlib
import json
import math
import runpy
import statistics
from pathlib import Path

DIGEST = "5443be116e0b9dd151817ea5b3d6e43528cd6d35813db2c2a678fa52dd4c714c"
SIDES = ("original", "harbor")
METRICS = ("exact_match", "normalized_edit_similarity", "normalized_cer", "cer")


def score(bundle, tasks, source, n):
    scorer = source / "run-evals/ocr_eval.py"
    if hashlib.sha256(scorer.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Use the pinned BrailleBench scorer")
    evaluate = runpy.run_path(str(scorer))["evaluate"]
    pin = json.loads((Path(__file__).parents[1] / "src/braillebench/manifest.json").read_bytes())
    labels = source / "real-braille-images/benchmark/labels.jsonl"
    assert hashlib.sha256(labels.read_bytes()).hexdigest() == pin["labels_sha256"]
    refs = {"grade-2-" + str(r["id"]): r["ground_truth"]
            for r in map(json.loads, labels.read_bytes().splitlines()) if r["grade"] == 2}
    assert len(refs) == 44 and n >= 2
    runs = {name: {side: [] for side in SIDES} for name in METRICS}
    for side in SIDES:
        for i in range(1, n + 1):
            trial = bundle / f"{side}_parity/trial{i}"
            assert {p.stem for p in trial.glob("*.json")} == set(refs)
            direct, adapted = [], []
            for name, truth in refs.items():
                item = json.loads((trial / f"{name}.json").read_bytes())
                assert (item["task"], item["side"], item["round"]) == (name, side, i)
                answer = item["transcription"]
                assert hashlib.sha256(answer.encode()).hexdigest() == item["output_sha"]
                target = (tasks / name / "tests/target.txt").read_bytes().decode()
                assert truth == target
                direct.append({"truth": truth, "predicted": answer})
                adapted.append({"truth": target, "predicted": answer})
            a, b = evaluate(direct), evaluate(adapted)
            for metric in METRICS:
                assert a[metric] == b[metric]
                runs[metric][side].append(a[metric])
    results = []
    for name, data in runs.items():
        result = {"benchmark_name": "BrailleBench Grade-2", "metric": name}
        for side, values in data.items():
            result[side] = f"{statistics.mean(values):.6f} \u00b1 {statistics.stdev(values)/math.sqrt(n):.6f}"
            result[f"{side}_runs"] = values
        results.append(result)
    return results


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Validation requires assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("tasks", type=Path)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--runs", type=int, default=2)
    args = parser.parse_args()
    print(json.dumps(score(args.bundle, args.tasks, args.upstream, args.runs), indent=2))

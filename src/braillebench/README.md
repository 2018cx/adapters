# BrailleBench: Grade-2 transcription

> Generated technical record for review. The contributor's own narrative is pending.

## Overview

This adapter covers the 44 Grade-2 images in [BrailleBench](https://arxiv.org/abs/2610.36195).
It uses each photograph once and scores the entire transcription. The remaining 215
Grade-1 photographs use a different writing convention and are outside this split.
No synthetic images or book-dataset extras enter the evaluation.

## What is BrailleBench?

The task is to read photographed Braille. In Grade 2, cells can encode contractions
whose meaning depends on context. Each image has an English reference in the upstream label file.

## Adapter Features

- Pinned [upstream checkout](https://github.com/Kartik0806/BrailleBench/tree/04a075a3cea8a72d635e5ea9dbe142c0673ebb1f).
  The generator checks SHA-256 for the label file and each image before use.
- Stable task names of the form `braillebench/grade-2-<id>`.
- Separate verifier. The agent image contains one photograph with a neutral filename.
- The optional vision agent sends exactly one photograph with the paper's zero-shot
  prompt. A general terminal agent may use image manipulation, which is a different condition.

## Generated Task Structure

| Path | Use |
| --- | --- |
| instruction.md, task.toml | Goal, artifact contract and resource limits |
| environment/Dockerfile, environment/image.png | Isolated input at /workspace/image.png |
| solution/solve.sh, solution/oracle.txt | Writes the public reference as an answer-file control |
| tests/Dockerfile, tests/test.sh, tests/grade.py, tests/target.txt | Offline comparison in a separate verifier |

## Run Evaluation / Harness

Run from `src/braillebench` after generating the local tasks below.

```bash
harbor run -c run_braillebench.yaml --jobs-dir "$PWD/jobs"
harbor run -p "$PWD/datasets/smoke" -a nop -e docker --jobs-dir "$PWD/jobs"
```

The oracle copies the public reference, so its reward tests the artifact path
and scoring contract. It measures no recognition ability. The verifier compares
UTF-8 bytes, allowing one optional terminal LF or CRLF. Any other change to
letter case, punctuation or spacing scores zero. Missing answers score zero.

The [oracle run](https://github.com/2018cx/adapters/actions/runs/51968753228)
scored 44/44 with zero exceptions. A separate [negative control](https://github.com/2018cx/adapters/actions/runs/51969258882)
submitted an incorrect answer and scored zero.

## Usage: Create Task Directories

```bash
uv run --frozen braillebench --output-dir datasets/braillebench
uv run --frozen braillebench --task-ids grade-2-5 --output-dir datasets/smoke
uv run --frozen braillebench --limit 2 --output-dir datasets/demo --overwrite
uv run --frozen python checks/check.py datasets/braillebench
```

For offline generation add `--upstream-dir /absolute/path/to/BrailleBench` pointing at
the pinned checkout. Existing tasks are skipped unless `--overwrite` is specified.
Use an empty directory when switching subsets. The upstream repo has no explicit
dataset redistribution license at this revision. The adapter retrieves source
files on demand. The [dataset PR](https://github.com/harbor-framework/harbor-datasets/pull/414)
uses checksum-pinned build inputs instead of redistributing images and labels.
For the registry version, run `python3 prepare_oracle.py` in the dataset directory
before using the oracle. The [Docker regression run](https://github.com/2018cx/adapters/actions/runs/51978473796)
passed 44/44 for both the local and registry layouts. With a stale reward of 1
and no submitted answer, the verifier wrote 0.

## Comparison with Original Benchmark (Parity)

The same `braillebench-vision@0.1.0` client called `gpt-5.4-2026-03-05` on all 44 images per run.
Each call used a fresh context, one image at high detail, medium reasoning, no tools,
the API defaults for temperature and generation length, and a 600 s HTTP timeout.
Five pilot pairs are separate from the runs below.

| Agent | Model | Metric | Runs | Dataset Size | Original (mean ± SEM) | Harbor (mean ± SEM) |
| --- | --- | --- | --- | --- | --- | --- |
| braillebench-vision@0.1.0 | gpt-5.4-2026-03-05 | exact_match | 2 | 44 (100%) | 0.022727 ± 0.000000 | 0.011364 ± 0.011364 |
| braillebench-vision@0.1.0 | gpt-5.4-2026-03-05 | normalized_edit_similarity | 2 | 44 (100%) | 0.208120 ± 0.003148 | 0.198767 ± 0.010457 |

Original: 1/44 and 1/44. Harbor: 0/44 and 1/44.

The ranges meet at 1/44. Paired MSE: 0.00025826. All three exact matches
came from the same image, so this comparison has little power to detect a small gap.

To measure partial transcriptions, we rescored all 176 saved outputs with the
upstream OCR script. Normalized edit similarity averages one score per image:
one minus the edit distance divided by the longer string length after normalization.
The run ranges overlap for this metric (original 0.211268, 0.204972; Harbor
0.188310, 0.209223). Exact match remains the only task reward.

The corpus-level error rates weight long transcriptions more heavily. Both
were higher on the independent Harbor generations, with disjoint run ranges:

| Diagnostic (lower is better) | Original (mean ± SEM) | Harbor (mean ± SEM) |
| --- | --- | --- |
| Normalized character error rate | 0.861719 ± 0.006343 | 0.925468 ± 0.005709 |
| Character error rate | 0.874722 ± 0.006343 | 0.941960 ± 0.007295 |

Holding predictions fixed and switching between upstream and verifier references
gave identical scores on all four measures. The two runs per side leave the
cause of the generation gap open. [Per-run scores](checks/ocr_results.json).

[Adapter PR](https://github.com/harbor-index/adapters/pull/157) |
[Hugging Face results](https://huggingface.co/datasets/harbor-index/parity-experiments-1/discussions/12) |
[Tracking PR](https://huggingface.co/datasets/harborframework/parity-experiments/discussions/408) |
[Pinned archive and metrics](https://huggingface.co/datasets/harbor-index/parity-experiments-1/tree/c9f88a299d6f00bbebd99053f26530fb34704dd9/adapters/braillebench) |
[Paired workflow](https://github.com/2018cx/adapters/actions/runs/51971348347) |
[Runner](https://github.com/2018cx/adapters/blob/fb4ef00/braille_full.py) |
[Download the run records](https://github.com/2018cx/adapters/blob/537d6207fd4496c7c762dba6dbc8e0e86c7ebb16/BrailleBench-Grade2-parity.zip?raw=true)

To check the records offline, unzip the bundle and pass the extracted adapter directory:

```bash
uv run --frozen python checks/verify_runs.py datasets/braillebench /path/to/adapters/braillebench
```

To reproduce the continuous metrics offline, point `upstream` at the pinned
checkout below. Install the scorer dependency once before working offline.

```bash
uv run --no-project --with sacrebleu python checks/ocr_metrics.py /path/to/adapters/braillebench datasets/braillebench upstream
```

To repeat the calls, check out the pinned source, set OPENAI_API_KEY on the host,
and use a fresh directory for each run. The two commands inside the loop incur
API charges. Both use the same prompt and source image bytes.

```bash
git clone https://github.com/Kartik0806/BrailleBench.git upstream
git -C upstream checkout 04a075a3cea8a72d635e5ea9dbe142c0673ebb1f
uv run --frozen braillebench --split parity --output-dir datasets/parity --upstream-dir upstream
for i in 1 2; do
  uv run --frozen python -m braillebench.original --upstream-dir upstream --run-dir runs/direct-$i --execute &
  direct=$!
  PYTHONPATH="$PWD/src" harbor run -p "$PWD/datasets/parity" -e docker --jobs-dir "$PWD/jobs" --job-name g2-$i --agent-import-path braillebench.agent:BrailleAgent -m openai/gpt-5.4-2026-03-05 -n 2 --max-retries 0
  wait "$direct"
done
```

## Notes & Caveats

The direct path reads the PNG from the original dataset. The Harbor path downloads
the same bytes from the task environment. The agent uses the first line of the
instruction as its prompt; the remaining lines specify file handling. Both paths
strip surrounding whitespace and keep any additional prose in the model response.
An API failure produces no score. The retained records include the response-ID hash,
input hash, prediction, usage and score for every completed call.

Separately, **GPT-6.3 Astra Medium achieved 27.27% exact match (12/44)** in a
tool-free Codex CLI screening run. The [upstream scorer](https://github.com/Kartik0806/BrailleBench/blob/04a075a3cea8a72d635e5ea9dbe142c0673ebb1f/run-evals/ocr_eval.py)
gave 15/44 after normalization. Only strict matches count toward the primary score.

## Installation / Prerequisites

Use Python 3.12+, uv, Harbor and Docker Compose. Run the commands below from
`src/braillebench`. Task generation uses only the Python standard library.

```bash
uv sync --frozen
uv tool install harbor==0.29.0
```

## Troubleshooting

If an upstream hash check fails, verify the revision and download the file again.
On older Harbor releases pass an absolute jobs directory to keep Docker Compose
from resolving artifact paths relative to the verifier build directory.
The verifier script delegates the reward write to grade.py at /logs/verifier/reward.txt.

## Citation

```bibtex
@article{jangra2026braillebench,
  title={Learning to Read Braille: Benchmarking and Improving Braille Recognition Capabilities of VLMs},
  author={Jangra, Kartik and Gawane, Atharva and Pulipaka, Siddharth and Karah, Hemachandran and Dabre, Raj},
  journal={arXiv preprint arXiv:2610.36195},
  year={2026}
}
```

## Authors & Contributions

Kartik Jangra, Atharva Gawane, Siddharth Pulipaka, Hemachandran Karah and Raj Dabre
created the original benchmark. Xiao Cui developed the Harbor adapter.

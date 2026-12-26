# BrailleBench

## Overview

This adapter covers the 44 Grade-2 images in [BrailleBench](https://arxiv.org/abs/2610.36195).
It uses each photograph once and scores the entire transcription. The remaining 215
Grade-1 photographs use a different writing convention and are outside this split.
No synthetic images or book-dataset extras enter the evaluation.

## What is BrailleBench?

The task is to read photographed Braille. In Grade 2, cells can encode contractions
whose meaning depends on context. Each image has a manually checked English reference.

## Adapter Features

- Pinned [upstream checkout](https://github.com/Kartik0806/BrailleBench/tree/04a075a3cea8a72d635e5ea9dbe142c0673ebb1f).
  The generator checks SHA-256 for the label file and each image before use.
- Stable task names of the form `braillebench/grade-2-<id>`.
- Separate verifier. The agent image contains one photograph with a neutral filename.
- The optional vision agent sends exactly one photograph with the paper's zero-shot
  prompt. A general terminal agent may use image manipulation, which is a different condition.

## Installation

Use Python 3.12+, uv, Harbor and Docker Compose. Run the commands below from
`src/braillebench`. Task generation uses only the Python standard library.

```bash
uv sync --frozen
uv tool install harbor==0.29.0
```

## Usage

```bash
uv run --frozen braillebench --output-dir datasets/braillebench
uv run --frozen braillebench --task-ids grade-2-5 --output-dir datasets/smoke
uv run --frozen braillebench --limit 2 --output-dir datasets/demo --overwrite
uv run --frozen python checks/check.py datasets/braillebench
```

For offline generation add `--upstream-dir /absolute/path/to/BrailleBench` pointing at
the pinned checkout. Existing tasks are skipped unless `--overwrite` is specified.
Use an empty directory when switching subsets. The upstream repo has no explicit
dataset redistribution license at this revision. This adapter distributes the
generator and hashes. Confirm terms with the dataset authors before registry upload.

## Generated Task Structure

| Path | Use |
| --- | --- |
| instruction.md, task.toml | Goal, artifact contract and resource limits |
| environment/Dockerfile, environment/image.png | Isolated input at /workspace/image.png |
| solution/solve.sh, solution/oracle.txt | Writes the public reference as an answer-file control |
| tests/Dockerfile, tests/test.sh, tests/grade.py, tests/target.txt | Offline comparison in a separate verifier |

## Run Evaluation

```bash
harbor run -c run_braillebench.yaml --jobs-dir "$PWD/jobs"
harbor run -p "$PWD/datasets/smoke" -a nop -e docker --jobs-dir "$PWD/jobs"
```

The oracle copies the public reference, so its reward tests the artifact path
and scoring contract. It measures no recognition ability. The verifier compares
UTF-8 bytes, allowing one optional terminal LF or CRLF. Any other change to
letter case, punctuation or spacing scores zero. Missing answers score zero.

## Comparison with Original Benchmark

| Agent | Model | Metric | Number of Runs | Dataset Size | Original Performance | Harbor Performance |
| --- | --- | --- | --- | --- | --- | --- |
| braillebench-vision | gpt-5.4-2026-03-05 | Exact match | 2 per side proposed | 44 | Pending | Pending |

The proposed parity scope is all 44 items on both sides, two independent runs
per side, using `gpt-5.4-2026-03-05` with medium reasoning and no tools. Confirm
the plan with Harbor Index before making billable calls. No parity results are
reported yet. Supply OPENAI_API_KEY only to the host. Use a different runs
directory and a fresh Harbor job for each repeat.

```bash
uv run --frozen braillebench --split parity --output-dir datasets/parity
uv run --frozen python -m braillebench.original --upstream-dir "$UPSTREAM" --run-dir runs/one
# After plan approval only, repeat for one and two:
uv run --frozen python -m braillebench.original --upstream-dir "$UPSTREAM" --run-dir runs/one --execute
PYTHONPATH="$PWD/src" harbor run -p "$PWD/datasets/parity" --jobs-dir "$PWD/jobs" \
  --agent-import-path braillebench.agent:BrailleAgent -m openai/gpt-5.4-2026-03-05 -n 4
```

For the offline wiring check, run `python checks/test_transport.py datasets/braillebench`
with Harbor installed. It intercepts the HTTP call, checks the request payloads and
simulates an answer upload. Compare the raw per-run proportions of exact matches.
Record API or delivery failures separately and recover missing trials before aggregation.

## Notes & Caveats

The paper extracts final transcriptions from answers with extra prose. The parity
runner strips surrounding whitespace and retains the complete message on both
sides; inspect any prose-bearing responses before deciding on an extraction
policy with the organizers. The terminal task requests a transcription only.
No grade, source filename or reference is added to the model prompt.
The tool-free screening experiment and tool-assisted agents are separate settings.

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

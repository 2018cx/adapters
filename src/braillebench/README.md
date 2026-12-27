# BrailleBench: Grade-2 transcription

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
- The original side is a direct runner over upstream images, not an execution
  of the upstream local model harness. [original.py](src/braillebench/original.py)
  and the Harbor host agent use the same [Responses client](src/braillebench/vision.py).
  Only the host contacts the model API. The sandbox has an empty host allowlist.
- Both paths use the adapter prompt: "Decode the Braille text shown in the image
  and output the transcription." The [upstream defaults](https://github.com/Kartik0806/BrailleBench/blob/04a075a3cea8a72d635e5ea9dbe142c0673ebb1f/run-evals/eval_common.py#L14-L63)
  are "Identify the Braille cells and translate them into plain text." and
  1,024 new tokens. We kept the screening prompt and left the API output limit
  unset on both sides. These runs compare delivery paths under one configuration.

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
This is stricter than the partial-credit metrics in the [upstream OCR scorer](https://github.com/Kartik0806/BrailleBench/blob/04a075a3cea8a72d635e5ea9dbe142c0673ebb1f/run-evals/ocr_eval.py).
A run can earn zero exact matches while decoding some characters correctly.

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
the pinned checkout. `--split parity` is an alias for `--split grade-2`: parity
uses all 44 images. Existing task files must match the current template, image
hash and labels before reuse. Inspect a mismatch before using `--overwrite`.
Use an empty directory when switching subsets. The upstream repo has no explicit
dataset redistribution license at this revision. The adapter retrieves source
files on demand. The [dataset PR](https://github.com/harbor-framework/harbor-datasets/pull/414)
uses checksum-pinned build inputs instead of redistributing images and labels.
[checks/export_registry.py](checks/export_registry.py) writes `prepare_oracle.py`
beside the registry's `dataset.toml`. Run `python3 prepare_oracle.py` there before
using the registry oracle. Locally generated tasks already include oracle files. The [Docker regression run](https://github.com/2018cx/adapters/actions/runs/51978473796)
passed 44/44 for both the local and registry layouts. A [repeat at 0159e62](https://github.com/2018cx/adapters/actions/runs/52036166831) also scored 44/44 on each layout. With a stale reward of 1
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
| braillebench-vision@0.1.0 | gpt-5.4-2026-03-05 | normalized_cer | 2 | 44 (100%) | 0.861719 ± 0.006343 | 0.925468 ± 0.005709 |
| braillebench-vision@0.1.0 | gpt-5.4-2026-03-05 | cer | 2 | 44 (100%) | 0.874722 ± 0.006343 | 0.941960 ± 0.007295 |
| braillebench-vision@0.1.0 | gpt-5.4-2026-03-05 | capped_macro_cer | 2 | 44 (100%) | 0.828568 ± 0.006455 | 0.845455 ± 0.014919 |
| braillebench-vision@0.1.0 | gpt-5.4-2026-03-05 | normalized_capped_macro_cer | 2 | 44 (100%) | 0.815751 ± 0.005043 | 0.824906 ± 0.008261 |

Original: 1/44 and 1/44. Harbor: 0/44 and 1/44.

The ranges meet at 1/44. Paired MSE: 0.00025826. All three exact matches
came from the same image, so this comparison has little power to detect a small gap.

To measure partial transcriptions, we rescored all 176 saved outputs with the
upstream OCR script. Normalized edit similarity averages one score per image:
one minus the edit distance divided by the longer string length after normalization.
The run ranges overlap for this metric (original 0.211268, 0.204972; Harbor
0.188310, 0.209223). Exact match remains the only task reward.

**Both corpus CER measures fail the range-overlap criterion.** They sum edits
before dividing by reference characters, so an explanation much longer than
the reference can contribute more than one error per character. The
[per-image CSV](checks/per_image.csv) covers all 88 pairs, including the only
exact-match disagreement (grade-2-221, run 1, direct only). [Per-run scores](checks/ocr_results.json).

We mark the agent **unmatching overall** because of the two corpus results.
As a post-hoc sensitivity check, the last two rows average
`min(1, edits / reference characters)` over the 44 images, once on raw
strings and once after upstream normalization. Each image contributes at
most 1/44 per run. Lower is better. The raw run ranges overlap (original
0.822113–0.835024; Harbor 0.830536–0.860374), as do the normalized ranges
(0.810707–0.820794 vs 0.816645–0.833168). These extra rows use the same
predictions; they do not replace the upstream metrics.

| Across two runs | Original | Harbor |
| --- | ---: | ---: |
| Output characters | 5,431 | 5,798 |
| Explicit inability to transcribe | 15 | 16 |
| Introductions to a proposed reading | 5 | 6 |
| Raw edits / reference characters | 5,516 / 6,306 | 5,940 / 6,306 |
| Normalized edits / reference characters | 5,434 / 6,306 | 5,836 / 6,306 |

The [prefix rules](checks/ocr_metrics.py) flag abstentions and preambles,
not API refusal codes. They never remove text. Across the 56 pairs with
neither output flagged, Harbor had 32 fewer raw edits and 41 fewer normalized
edits. In the other 32 pairs it had 456 and 443 more. On image 182 alone,
Harbor abstained in 2/2 runs (223 characters each) and the direct model in
0/2 (32 and 28 characters). Against a 42-character reference, this added
318 of the net 424 raw edits. Image 180 moved the other way
(242 fewer). These are descriptive differences in independent generations.
Two runs do not establish why the model chose those responses.

The request hashes match within all 88 pairs. Both paths use the same
`strip()` before scoring. Replaying each saved prediction through both clients
with a mocked API and padded whitespace gave identical answer bytes in all
176 cases. Switching the source of reference text also preserved all four
metrics. Neither check requires a new model call.

### Repeated-image check

We repeated grade-2-182 ten times per path with the same snapshot, client,
image and prompt as the full runs. The existing prefix rule flagged
**6/10 direct and 4/10 Harbor** outputs as abstentions in the new sample.
Both paths scored 0/10 exact. Four pairs had only a direct abstention,
two only a Harbor abstention, two both and two neither. The original two pairs had 0/2 and 2/2 respectively. The samples are reported
separately because this image was selected after inspecting the corpus gap.
All 20 new requests have the original input digest and distinct response-ID
hashes, also distinct from the 176 full-run responses. These calls measure
variability on one image and leave the two corpus CER results unchanged.

[Per-call diagnostics](checks/repeat_182.csv) |
[Runner](https://github.com/2018cx/adapters/blob/6e660da538a00be691fbd3011fe92ab6cb1f9034/repeat182.py) |
[Five two-pair shards](https://github.com/2018cx/adapters/actions/runs/52035182821)

### Records and reproduction

[Adapter PR](https://github.com/harbor-index/adapters/pull/157) |
[Hugging Face results](https://huggingface.co/datasets/harbor-index/parity-experiments-1/discussions/12) |
[Tracking PR](https://huggingface.co/datasets/harborframework/parity-experiments/discussions/408) |
[Pinned archive and metrics](https://huggingface.co/datasets/harbor-index/parity-experiments-1/tree/c9f88a299d6f00bbebd99053f26530fb34704dd9/adapters/braillebench) |
[Paired workflow](https://github.com/2018cx/adapters/actions/runs/51971348347) |
[Runner](https://github.com/2018cx/adapters/blob/fb4ef00/braille_full.py) |
[Download the run records](https://github.com/2018cx/adapters/blob/537d6207fd4496c7c762dba6dbc8e0e86c7ebb16/BrailleBench-Grade2-parity.zip?raw=true)

The [workflow runner](https://github.com/2018cx/adapters/blob/fb4ef00/braille_full.py#L69-L128)
split each round into eight shards and ran the two paths concurrently.
The [local direct runner](src/braillebench/original.py) processes the same
44 pinned PNGs serially. Both pass the original bytes to
[`vision.transcribe`](src/braillebench/vision.py) and compare the stripped
text to the unchanged ground truth. The manifest and the Python syntax trees
of `vision.py`, `original.py` and `agent.py` match the workflow revision
`fb4ef00`. The scheduling and receipt formats differ.

To check the records offline, unzip the bundle and pass the extracted adapter directory:

```bash
uv run --frozen python checks/verify_runs.py datasets/braillebench /path/to/adapters/braillebench
```

To reproduce the continuous metrics offline, point `upstream` at the pinned
checkout below. Install the scorer dependency once before working offline.

```bash
uv run --no-project --with sacrebleu python checks/ocr_metrics.py /path/to/adapters/braillebench datasets/braillebench upstream --breakdown /tmp/per_image.csv
diff checks/per_image.csv /tmp/per_image.csv
uv run --no-project --with harbor==0.29.0 python checks/test_transport.py datasets/braillebench /path/to/adapters/braillebench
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
instruction as its prompt. Neither parity path sends the remaining lines about
file handling, spelling, punctuation or the ban on explanations. Both strip
surrounding whitespace and score all other prose, including preambles and
abstentions. A model given the full instruction may respond differently.
The client makes a single HTTP request with a 600 s timeout and no retry.
An API failure produces no score. The retained records include the response-ID hash,
input hash, prediction, usage and score for every completed call.

**GPT-6.3 Astra Medium achieved 27.27% exact match (12/44)** in a separate
host-side Codex CLI difficulty screen. Each `codex exec` ran in a new temporary
directory with only `image.png`, the adapter prompt and an instruction to use
only the attachment. We disabled shell tools, web search, memory reads and
subagents. Each accepted session had one completed turn and no tool events.
Replaying the raw final messages against the verifier reproduced 12/44.
The screening script also removed trailing notes from ten messages. This left
strict accuracy unchanged; normalized match on extracted text was 15/44.

This informational screen used the host's model connection outside Harbor. It provides no
in-container CLI score. An installed CLI would require a separate setup with
access to its inference service; the provided YAML runs the offline oracle.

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
created the original benchmark. Xiao Cui developed the Harbor adapter with AI assistance.

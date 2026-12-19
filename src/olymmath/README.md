# OlymMATH → Harbor Adapter

## Overview

This adapter packages 396 of 400 pinned OlymMATH records as Harbor tasks. The benchmark covers olympiad mathematics in English and Chinese, with easy and hard strata. The source and its license are in [RUCAIBox/OlymMATH](https://github.com/RUCAIBox/OlymMATH/tree/94e19ffb8b7b7abe0f10f0015620c2e1eb57bf67). See Notes & Caveats for the four excluded records.

## What is OlymMATH?

[OlymMATH](https://github.com/RUCAIBox/OlymMATH) is a bilingual, short-answer olympiad benchmark. The model places its final answer in a LaTeX box. The original evaluator extracts the last boxed answer and checks mathematical equivalence; an individual correct completion receives one point.

## Adapter Features

- Upstream dataset files, scorer source, and license are checked against pinned SHA-256 digests.
- Bilingual prompts and answers come from the same upstream release. Task identifiers remain stable across regenerated datasets.
- The verifier runs in a separate, network-disabled Docker environment and uses pinned symbolic-scoring dependencies.
- For the paired experiment, a versioned single-completion wrapper sends only the upstream user prompt, with no tools. Harbor's wrapper writes the returned text to the answer artifact and runs its separate verifier. The direct side grades an independent completion using the original scoring rule. This is a host-side single-turn wrapper, not a stock CLI-agent compatibility test.

## Generated Task Structure

```text
datasets/olymmath/<task-id>/
├── task.toml
├── instruction.md
├── environment/Dockerfile
├── solution/{solve.sh,oracle.txt}
└── tests/{Dockerfile,test.sh,grade.py,upstream_helpers.py,answer.json,LICENSE.olymmath}
```

## Run Evaluation / Harness

With Linux/Docker and Harbor 0.29.0, generate the dataset and run the Oracle from the repository root:

```bash
harbor run -p datasets/olymmath -a oracle --n-concurrent 4
```

The [Oracle job](https://github.com/2018cx/adapters/actions/runs/50428305472) obtained reward 1 on all 396 tasks with no exceptions. Registry commands do not apply until the dataset is registered.

## Usage: Create Task Directories

From the repository root:

```bash
ROOT="$PWD"
cd src/olymmath
uv run olymmath --split full --output-dir "$ROOT/datasets/olymmath"
uv run olymmath --split parity --output-dir "$ROOT/datasets/olymmath-parity"
```

`--upstream-dir` accepts a local checkout of the pinned source. `--task-ids` selects exact identifiers; `--limit` bounds generation. Use fresh output directories to avoid mixing scopes.

## Comparison with Original Benchmark (Parity)

| Agent | Model | Metric | Number of Runs | Dataset Size | Original Benchmark Performance | Harbor Adapter Performance |
|---|---|---|---:|---:|---:|---:|
| olymmath-luna-single-completion@1.0.0 | gpt-6-luna (Low) | pass@1 | 3 | 40 | 41.67% ± 3.00 pp | 40.83% ± 5.46 pp |
| olymmath-luna-single-completion@1.0.0 | gpt-6-luna (Low) | pass@1 | 2 | 396 | 54.55% ± 2.78 pp | 52.65% ± 1.64 pp |

**40-task subset:** original 16/40, 15/40, 19/40 (37.50–47.50%); Harbor 18/40, 12/40, 19/40 (30.00–47.50%). The observed ranges overlap. All 120 prompt hashes and Harbor-response cross-grades matched; no caps or execution exceptions. The 8-task preflight is excluded. The subset includes both languages of ten hash-selected problems per difficulty. [Rounds 1–2 Low per-task records](luna_results.json) (the file also preserves a separately labeled diagnostic, excluded from all Low results) · [Round 3 artifact](https://github.com/2018cx/adapters/actions/runs/50442251693/artifacts/17290578905).

**396-task release:** original 227/396, 205/396 (51.77–57.32%); Harbor 215/396, 202/396 (51.01–54.29%). The observed ranges overlap at 51.77–54.29%. Each round covers the full released set exactly once per arm. Verification checked eight artifact digests, 1,584 distinct completion IDs, 792 matched prompt pairs, and 792 same-response cross-grades. The sole cap (Harbor round 1, `olymmath-hard-94-zh`) was retained and scored. [Paired workflow](https://github.com/2018cx/adapters/blob/c09db6befc9bf29783b8fe212daab7f6af08f6e1/.github/workflows/olymmath-luna-low-full396.yml) · [Actions run and artifacts](https://github.com/2018cx/adapters/actions/runs/50444051926) · [Verified result summary](luna_low_full396_results.json).

The scopes are reported separately in [parity metadata](parity_experiment.json). No results are pooled. Estimated inference cost for the two reported Low comparisons was $1.47 (205,634 input and 2,906,655 output tokens, zero cached input, using [OpenAI public standard pricing](https://developers.openai.com/api/docs/models/gpt-6-luna#pricing); excludes the preflight and other diagnostics).

Reproduce both arms of the 40-task Low comparison with the [pinned paired workflow](https://github.com/2018cx/adapters/blob/3e6c787808ed2abe65ceeb51bf6bb431f9b7aba8/.github/workflows/olymmath-luna-low.yml). Its first step fetches the exact adapter and upstream commits; its run step embeds the complete Python runner for both arms. With the documented dependencies installed and `OPENAI_API_KEY` supplied securely, execute that step on Linux/Docker with the same `PYTHONPATH`.

The paired workflow's two shell steps can also be executed locally in a fresh directory; set `OPENAI_API_KEY` through your environment before running this. This example replays only the 40-task workflow. The separately pinned full-release workflow linked above runs two rounds in four shards per round.

```bash
mkdir olymmath-parity-replay
cd olymmath-parity-replay
curl -fLsS https://raw.githubusercontent.com/2018cx/adapters/3e6c787808ed2abe65ceeb51bf6bb431f9b7aba8/.github/workflows/olymmath-luna-low.yml -o workflow.yml
python -m pip install 'PyYAML==6.0.3'
python - <<'PYTHON'
import os, subprocess, yaml
with open("workflow.yml") as f:
    steps = yaml.safe_load(f)["jobs"]["pilot"]["steps"]
os.environ["PYTHONPATH"] = os.getcwd() + ":" + os.getcwd() + "/adapter/src/olymmath/src"
os.environ["HARBOR_TELEMETRY_ENABLED"] = "false"
for step in steps[:2]:
    env = dict(os.environ)
    if step is steps[0]:
        env.pop("OPENAI_API_KEY", None)
        env.update(step["env"])
    subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], env=env, check=True)
PYTHON
```

The workflow records per-request model IDs, prompt hashes and output token usage. [Low run and artifacts](https://github.com/2018cx/adapters/actions/runs/50438533463).

## Notes & Caveats

- Both languages of EASY-29 and HARD-96 are excluded from the release and parity sets. The EASY-29 key omits a valid mirrored answer; HARD-96's stated strict bound conflicts with the key. Included prompts and keys are unmodified.
- The generic Harbor instructions append an artifact destination; the single-turn parity wrapper removes only that sentence before calling the model, so the model-facing prompt is byte-identical to the direct side.
- OpenAI [first released GPT-6 Luna on 2026-09-22](https://developers.openai.com/api/docs/changelog#:~:text=Released%20GPT%2D6%20Sol). The [model catalog](https://developers.openai.com/api/docs/models/gpt-6-luna#snapshots) lists only `gpt-6-luna`, the ID returned by the API for these runs. The release date is provenance, not an immutable snapshot ID. The 40-task estimates are subset results. The comparison exercises the host-side wrapper and the separate Docker verifier, not a stock CLI agent.
- Companion submissions: [Harbor dataset registration PR #384](https://github.com/harbor-framework/harbor-datasets/pull/384) · [Hugging Face raw parity and Oracle archive PR](https://huggingface.co/datasets/harborframework/parity-experiments/discussions/382) · [Pinned public evidence mirror](https://huggingface.co/datasets/daodandaodan/olymmath-harbor-parity/tree/6ecbe4ef4b07b59f28309197c1e3dba8c6a9c5e1/adapters/olymmath). The official archive repository rejected new files because its repository-wide file limit was exceeded; the submission links to this immutable mirror.

## Installation / Prerequisites

Install Linux/Docker, Python 3.12, uv, and Harbor 0.29.0. Run `uv sync --locked` in `src/olymmath`. Generating tasks requires the pinned upstream files; running the paired model comparison additionally requires a Responses API key.

## Troubleshooting

If an upstream file fails validation, use the documented source commit rather than a moving branch. If generation finds an excluded legacy record, use a fresh output directory. If Docker has insufficient resources, reduce Harbor concurrency and rerun; do not count execution exceptions as wrong predictions.

## Citation

Cite [OlymMATH and its upstream paper](https://github.com/RUCAIBox/OlymMATH#citation). The benchmark authors are credited in each generated `task.toml`.

```bibtex
@misc{sun2025olymmath,
  title = {Challenging the Boundaries of Reasoning: An Olympiad-Level Math Benchmark for Large Language Models},
  author = {Sun, Haoxiang and Min, Yingqian and Chen, Zhipeng and Zhao, Wayne Xin and Liu, Zheng and Wang, Zhongyuan and Fang, Lei and Wen, Ji-Rong},
  year = {2025},
  eprint = {2503.21380},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2503.21380}
}
```


## Authors & Contributions

Adapter contributor: [Xiao Cui (@2018cx)](https://github.com/2018cx). Original benchmark and grader: the [OlymMATH authors](https://github.com/RUCAIBox/OlymMATH#citation).

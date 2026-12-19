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
| olymmath-luna-single-completion@1.0.0 | gpt-6-luna (Low) | pass@1 | 2 | 40 | 38.75% ± 1.25 pp | 37.50% ± 7.50 pp |

Original runs: 16/40 and 15/40 (37.5–40.0%). Harbor runs: 18/40 and 12/40 (30.0–45.0%). The ranges overlap. There were no capped responses or Harbor exceptions. Prompt hashes matched on all 80 pairs, and the original-style and Harbor graders agreed on all 80 Harbor responses. The 8-task preflight is excluded from the summary. A supplementary Medium run scored 24/40 (original) and 27/40 (Harbor); it is not included in the Low mean or SEM.

The 40 records are the English and Chinese versions of ten hash-selected problems per difficulty, excluding the disputed pairs. See [the parity metadata](parity_experiment.json) and [the per-task records](luna_results.json).

Reproduce both Low arms with the [pinned paired workflow](https://github.com/2018cx/adapters/blob/3e6c787808ed2abe65ceeb51bf6bb431f9b7aba8/.github/workflows/olymmath-luna-low.yml). Its first step fetches the exact adapter and upstream commits; its run step embeds the complete Python runner for both arms. With the documented dependencies installed and `OPENAI_API_KEY` supplied securely, execute that step on Linux/Docker with the same `PYTHONPATH`.

The paired workflow's two shell steps can also be executed locally in a fresh directory; set `OPENAI_API_KEY` through your environment before running this. The only workflow executed is the pinned version linked above.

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

The workflow records per-request model IDs, prompt hashes and output token usage. [Low run and artifacts](https://github.com/2018cx/adapters/actions/runs/50438533463) · [Medium run and artifacts](https://github.com/2018cx/adapters/actions/runs/50438789949).

## Notes & Caveats

- Both languages of EASY-29 and HARD-96 are excluded from the release and parity sets. The EASY-29 key omits a valid mirrored answer; HARD-96's stated strict bound conflicts with the key. Included prompts and keys are unmodified.
- The generic Harbor instructions append an artifact destination; the single-turn parity wrapper removes only that sentence before calling the model, so the model-facing prompt is byte-identical to the direct side.
- The API returned the model alias `gpt-6-luna`, not a dated snapshot. The 40-task estimates are subset results. They do not report results for stock CLI agents or represent team approval of the configuration.
- Registry publication and the parity dataset publication are separate from this adapter PR.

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

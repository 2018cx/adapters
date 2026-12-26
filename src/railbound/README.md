# Railbound Hard200

## Overview

This adapter evaluates first-attempt planning on Railbound-Bench Hard200.
[Li et al.](https://arxiv.org/html/2611.28726) report **19.5% first-attempt success
(S@1, 39/200) for GPT-6 Astra** on the full Hard200 split. This published baseline
uses a different model and sample size from the adapter parity study.

## What is Railbound-Bench?
Single-turn multimodal planning (S@1), not the five-attempt repair metric.
Source: https://github.com/liaoyanqing666/Railbound_Bench at fc24a7a51d4ca2647fd8df70bb7400988f44061c.
Paper: https://arxiv.org/abs/2611.28726. Upstream code and puzzles: Apache-2.0.

## Adapter Features
The custom host agent sends only the upstream image_rules prompt and rendered PNG,
in that order. No tools, feedback or extraction. The verifier runs the original
validator on the raw response. The solution copies the upstream additions JSON.
The reference and validator are outside the Docker build context.

## Generated Task Structure
Each task contains instruction.md, task.toml, environment/board.png, a Dockerfile,
solution/solve.sh with answer.json, and tests/test.sh with the validator and input level.

## Dataset Information
Hard200: 200 tasks. Extended1000 and Controlled180 are separate datasets.
The provisional parity set samples every tenth ID starting at EH-0001 (20 tasks),
before observing model scores. This is a development subset, not an estimate
of the entire leaderboard. Use full for definitive comparisons.

## Installation / Prerequisites
Python 3.12, uv, Git and Docker with Compose v2 are required. Use Linux for rendering.

## Usage: Create Task Directories
From this directory, with Python 3.12, uv, Docker and Compose v2:
```bash
git clone https://github.com/liaoyanqing666/Railbound_Bench
git -C Railbound_Bench checkout fc24a7a51d4ca2647fd8df70bb7400988f44061c
uv run railbound --output-dir full
uv run railbound --split parity --output-dir parity
uv run python check.py full 200
uv run --with harbor==0.25.0 harbor run -p parity -a oracle -n 5
```
Additional flags: --limit 2, --task-ids eh-0001 eh-0011, --overwrite.

## Run Evaluation
Use the oracle command above for reference solutions. For model evaluation, install
the upstream source and select the dedicated one-shot agent below.

## Comparison with Original Benchmark (Parity)

| Agent | Model | Metric | Number of Runs | Dataset Size | Original Performance | Harbor Performance |
|---|---|---|---|---|---|---|
| railbound 0.1.0 | gpt-5.4-mini-2026-03-17 | S@1 | 3 planned | 20 | Pending | Pending |
Pending. Use the same upstream model configuration and credentials on both sides.
Place no credentials in the task or in tracked files. Use a fresh output directory
on each run. In Bash:
```bash
export PYTHONPATH="$PWD/Railbound_Bench:$PWD/src"
export RAILBOUND_CONFIG="$PWD/checks/mini.json"
args=()
for i in {1..200..10}; do args+=(--level-id "$(printf 'EH-%04d' "$i")"); done
(cd Railbound_Bench && uv run --project .. python benchmark.py --config "$RAILBOUND_CONFIG" --rounds 1 "${args[@]}")
uv run --with harbor==0.25.0 harbor run -p parity --agent-import-path railbound.agent:RailboundAgent -m openai/gpt-5.4-mini-2026-03-17 -n 5 --max-retries 0
```
Alternate native and Harbor runs for three matched pairs. Report raw S@1 arrays,
means, sample SEM, costs and infrastructure exclusions. Inspect truncation,
provider errors and timeouts before counting any trial. Do not substitute oracle
scores for model parity.

## Notes & Caveats
Use the dedicated agent, not a shell agent. The preliminary sampler assumes
no periodic structure in ID order; verify coverage before using it for submission.
No model scores or one-hour runtime guarantee are claimed.

## Troubleshooting
If a generation ends with a length error, classify the attempt as incomplete.
Use the same renderer, fonts, Pillow and upstream commit on both arms.

## Authors & Contributions
Xiao Cui (2018cx): Harbor adaptation, verification and evaluation.
The original authors developed the puzzles, prompts, model interface and validator.

## Citation
```bibtex
@misc{li2026seeing,
  title={Seeing Is Not Planning: Spatiotemporal Planning and Plan Repair in Multimodal LLMs},
  author={Li, Siyuan and Lin, Ethan and Li, Xiang and Liu, Tianming},
  year={2026}, eprint={2611.28726}, archivePrefix={arXiv}
}
```
Siyuan Li, Ethan Lin, Xiang Li and Tianming Liu. Seeing Is Not Planning:
Spatiotemporal Planning and Plan Repair in Multimodal LLMs, 2026.

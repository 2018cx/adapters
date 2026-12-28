# OlymMATH-LEAN for Harbor

## Overview

This adapter turns 76 olympiad statements into whole-proof completion tasks.
A submission is a Lean source file. A separate offline container checks whether
the submitted proof establishes the original theorem.

## What is OlymMATH-LEAN?

The [formal split](https://huggingface.co/datasets/RUC-AIBOX/OlymMATH/blob/2c6532ea2cf929ac1c421532af5951553eaee727/data/OlymMATH-LEAN.jsonl)
has 150 records. Each pairs a formal statement with a complete Lean reference
file. This adapter uses neither the informal solution nor the numerical answer.

## Adapter Features

The prompt contains the original `formal_statement`, including its supporting
definitions. The agent writes `/logs/artifacts/Candidate.lean`. Only that source
file enters verification. The verifier compiles it separately from the original
goal, checks the elaborated theorem type, restores the original supporting
declarations, then replays the proof's transitive dependencies in the Lean
kernel. Only `propext`, `Quot.sound` and `Classical.choice` are permitted as
axioms of the final proof. The type comparison aligns universe parameters by
position, so helper lemmas can change fresh names but not the universe arity.
Candidate compilation timeout scores 0. A timeout or signal in the final
trusted checker aborts grading without a reward.

`WholeProofAgent` sends the task instruction in a single request with a shared
prefix asking for Lean source only. It writes the final message verbatim to
`Candidate.lean` and checks the delivered bytes in the paired runner. The agent
receives no tools, examples, reference proof or compile feedback.

## Generated Task Structure

```text
lean-<source index>/
  task.toml
  instruction.md
  environment/Dockerfile
  solution/{solve.sh,reference.lean}
  tests/{Dockerfile,Goal.lean,Check.lean,grade.py,test.sh}
```

## Run Evaluation / Harness

From the adapter directory, generate the tasks as below, then run:

```sh
uvx --from harbor==0.29.0 harbor run -p datasets/olymmath-lean -a oracle -e docker -n 2 --max-retries 0
docker build -t lean-offline:verified src/olymmath_lean/task-template/tests
uv run python checks/test_verifier.py
uv run python checks/test_interruptions.py
```

All 76 reference proofs scored 1 in isolated Harbor grading (76/76).
To reproduce the receipt audit, download the four `oracle-lean-*.zip` artifacts
from the [Harbor run](https://github.com/2018cx/adapters/actions/runs/52245676119)
without extracting them. Run `uv run python checks/check_oracle.py oracle-lean-*.zip --output oracle.json`.
The check compares the original proof hashes and the raw reward files against the
trial records, and rejects duplicates, missing IDs and kernel panic messages.
The Oracle and parity receipts identify the original task checksums. The
subsequent verifier revision adds controls for line-leading Finset cardinality,
universe renaming, changed arity and interrupted verification. The archived
scores are from the original runs.

## Usage: Create Task Directories

```sh
uv run olymmath-lean --output-dir datasets/olymmath-lean
uv run python checks/check_split.py datasets/olymmath-lean
uv run olymmath-lean --output-dir sample --task-ids lean-0 lean-16
```

Pass `--source /path/to/OlymMATH-LEAN.jsonl` to the generator and split check
to use the pinned file offline. The generator validates its SHA-256, skips
existing task directories by default and supports `--overwrite` and `--limit`.

## Comparison with Original Benchmark (Parity)

**The results meet the parity criterion.** We ran two complete rounds over
all 76 tasks per side. All 304 independent attempts received a score, including
the first test pair in round one. No attempts were replaced.

| Agent | Model | Metric | Runs | Dataset Size | Original (mean ± SEM) | Harbor (mean ± SEM) |
|-------|-------|--------|------|--------------|-----------------------|---------------------|
| olymmath-lean-whole-proof@0.1.0 | openai.gpt-5.4-2026-03-05 | pass@1 | 2 | 76 (100%) | 0.16447368 ± 0.00657895 | 0.13157895 ± 0.02631579 |

One upstream statement, `lean-133`, supplies the general lemma needed to solve
the goal with `exact a_lt_five 2018`. This is a specialization task. All four
attempts passed. Keeping the frozen split gives the scores above; excluding
that item gives 23/150 direct and 18/150 Harbor across both rounds.

Direct: **13/76, 12/76**. Harbor: **12/76, 8/76**. The mean squared difference
between paired round rates was 0.001472. Uncertainty is the sample SEM across
the two rounds. [Per-round scores and task disagreements](https://github.com/2018cx/adapters/tree/521cb8b34865d13c93a2714ab450d7f7e500aa48/adapters/olymmath-lean/results_collection).

[Adapter #167](https://github.com/harbor-index/adapters/pull/167) · [Dataset #420](https://github.com/harbor-framework/harbor-datasets/pull/420) · [Pinned receipts](https://github.com/2018cx/adapters/tree/521cb8b34865d13c93a2714ab450d7f7e500aa48/adapters/olymmath-lean) · [Parity PR #410](https://huggingface.co/datasets/harborframework/parity-experiments/discussions/410)

The [upstream bridge](https://github.com/2018cx/OlymMATH/tree/c1e1c2aee5bafb09bcf77b589c2061b65dbf3a5a/harbor_lean)
reads raw statements. Harbor passes rendered instructions to `WholeProofAgent`.
Both use the same single-response client with `openai.gpt-5.4-2026-03-05`
on Bedrock Mantle, medium effort, 32,768 maximum output tokens, a 1,500 s
request timeout and no tools or compiler feedback. The client writes the final
text verbatim. Both arms apply this subset's strict kernel check; the direct
arm bypasses Harbor orchestration. This tests transport and delivery, not
agreement with a separately published official scorer.

Generate the full parity split and check the request bytes without making any model calls:

```sh
uv run olymmath-lean --split parity --output-dir tasks
PYTHONPATH=src:checks uv run --with harbor==0.29.0 python -c 'import offline, pathlib; offline.check_prompts(pathlib.Path("tasks"))'
```

For a new paid run, set `AWS_BEARER_TOKEN_BEDROCK` only on the calling host.
Build the verifier image as above. Example of one pair (use a fresh output
directory per task and round):

```sh
uv run python -m olymmath_lean.original --task lean-4 --output direct/r1/lean-4
PYTHONPATH=src uvx --from harbor==0.29.0 harbor run -p tasks/lean-4 --agent-import-path olymmath_lean.agent:WholeProofAgent -m bedrock/openai.gpt-5.4-2026-03-05 -e docker --max-retries 0
```

To reproduce the statistics without model calls, download the
[results ZIP](https://codeload.github.com/2018cx/adapters/zip/521cb8b34865d13c93a2714ab450d7f7e500aa48)
as `results.zip` and the [oracle JSON](https://raw.githubusercontent.com/2018cx/adapters/521cb8b34865d13c93a2714ab450d7f7e500aa48/adapters/olymmath-lean/oracle/oracle.json)
as `oracle.json`. Run from this adapter directory:

```sh
uv run python checks/check_pairs.py --oracle oracle.json results.zip
```

The script checks request hashes against the upstream statements, distinct
response IDs, task checksums and the full score grid. It also accepts the raw
ZIPs from the [first pair](https://github.com/2018cx/adapters/actions/runs/52250472817)
and [remaining 302 trials](https://github.com/2018cx/adapters/actions/runs/52251239589).
The runs reported 98,236 input and 5,215,517 output tokens, approximately
$86.33 at Bedrock list rates ($2.75 and $16.50 per million tokens respectively).

## Notes & Caveats

The same output-only prefix and token limit apply to both routes. Reaching
the output limit counts as an attempt, and a missing proof scores zero. The
archive contains receipts with answer hashes, not model-generated proof text.

The [initial screen](https://github.com/2018cx/adapters/actions/runs/52241618839)
used Lean 4.24.0 and Mathlib commit `f897ebcf72cd16f89ab4577d0c826cd14afaafc7`.
The [manifest](checks/selection.csv) records the first result for every ID.
Of 150 references, 64 declared axioms (one also failed to compile), seven more
needed compiler-trust axioms and three more exceeded the default heartbeat
budget. The 76 first-pass candidates comprise 47 algebra, 15 number theory,
10 geometry and 4 combinatorics problems. Later diagnostics do not change
the split. Selection is based on reference verification, not model difficulty.
Scores on this subset are not estimates for the 150-problem benchmark.

The verifier expects ordinary Lean proof scripts. It rejects source-level
placeholders, extra imports and executable metaprogramming. Helper lemmas are
allowed. A proof relying on native evaluation for the final theorem will not pass.
The agent image intentionally provides no Lean feedback.

## Installation / Prerequisites

Use Python 3.12, uv, Docker with Compose, and a Linux x86-64 host.
The first build downloads Lean, Mathlib and its cache. Reuse the Docker
build cache across tasks. Allow 6 GiB of RAM per concurrent verifier.

## Troubleshooting

Use the source revision linked above if the digest check fails. For a verifier
build failure, check available disk space and access to GitHub and the Mathlib
cache. Inspect the verifier log before attributing a failure to a proof.

## Citation

Sun et al. (ACL 2026). [Challenging the Boundaries of Reasoning: An Olympiad-Level Math Benchmark for Large Language Models](https://aclanthology.org/2026.acl-long.792/).

The upstream repository provides the following preprint citation:

```bibtex
@misc{sun2025challengingboundariesreasoningolympiadlevel,
      title={Challenging the Boundaries of Reasoning: An Olympiad-Level Math Benchmark for Large Language Models},
      author={Haoxiang Sun and Yingqian Min and Zhipeng Chen and Wayne Xin Zhao and Zheng Liu and Zhongyuan Wang and Lei Fang and Ji-Rong Wen},
      year={2025},
      eprint={2503.21380},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2503.21380},
}
```

## Authors & Contributions

RUC-AIBOX published the [upstream dataset](https://huggingface.co/datasets/RUC-AIBOX/OlymMATH)
under the MIT license. Harbor adaptation: Xiao Cui.

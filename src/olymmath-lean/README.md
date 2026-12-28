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
axioms of the final proof. The reward is binary.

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
```

All 76 reference proofs scored 1 in isolated Harbor grading (76/76).
To reproduce the receipt audit, download the four `oracle-lean-*.zip` artifacts
from the [Harbor run](https://github.com/2018cx/adapters/actions/runs/52245676119)
without extracting them. Run `uv run python checks/check_oracle.py oracle-lean-*.zip --output oracle.json`.
The check compares the original proof hashes and the raw reward files against the
trial records, and rejects duplicates, missing IDs and kernel panic messages.
[Verifier controls](https://github.com/2018cx/adapters/actions/runs/52245012327)
exercise two valid proofs and seven invalid or missing submissions.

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

**Proposed, pending confirmation.** Run three paired rounds of seven tasks per
arm (42 completions). Within each subject sort the UTF-8 source IDs by ascending
SHA-256 and take four algebra and one each of number theory, geometry and
combinatorics. This fixes IDs 108, 121, 106, 100, 59, 53 and 4 before inference.

The [upstream bridge](https://github.com/2018cx/OlymMATH/tree/harbor-lean/harbor_lean)
reads raw statements. Harbor passes rendered instructions to `WholeProofAgent`.
Both use the same single-response client with `openai.gpt-5.4-2026-03-05`
on Bedrock Mantle, medium effort, 32,768 maximum output tokens, a 1,500 s
request timeout and no tools or compiler feedback. The client writes the final
text verbatim. Both arms apply this subset's strict kernel check; the direct
arm bypasses Harbor orchestration. This tests transport and delivery, not
agreement with a separately published official scorer.

Generate the sample and check the request bytes without making any model calls:

```sh
uv run olymmath-lean --split parity --output-dir tasks
PYTHONPATH=src:checks uv run --with harbor==0.29.0 python -c 'import offline, pathlib; offline.check_prompts(pathlib.Path("tasks"))'
```

After confirmation, set `AWS_BEARER_TOKEN_BEDROCK` only on the calling host.
Build the verifier image as above. Example of one pair (use a fresh output
directory per task and round):

```sh
uv run python -m olymmath_lean.original --task lean-4 --output direct/r1/lean-4
PYTHONPATH=src uvx --from harbor==0.29.0 harbor run -p tasks/lean-4 --agent-import-path olymmath_lean.agent:WholeProofAgent -m bedrock/openai.gpt-5.4-2026-03-05 -e docker --max-retries 0
```

Compare pass@1 as mean and SEM across rounds, paired MSE and range overlap.
Preserve infrastructure failures separately. No live model scores are claimed.

## Notes & Caveats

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

## Authors & Contributions

RUC-AIBOX published the [upstream dataset](https://huggingface.co/datasets/RUC-AIBOX/OlymMATH)
under the MIT license. Harbor adaptation: Xiao Cui.

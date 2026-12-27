# Extended Easy: live scoring controls

These boards come from the upstream Extended Easy split. They test whether
a model answer reaches the isolated grader and whether the two simulators
give the same verdict on the same answer. The Hard200 estimates use only
Hard200 boards.

Each arm made its own tool-free image_rules request at medium effort.
Harbor 0.25.0 used a separate offline verifier, a 2.2 agent timeout
multiplier and zero automatic retries. The smallest-budget control used
`gpt-5.5-2026-04-23` with a 98,304-token cap.

**Extended Easy controls.** We sorted the 598 upstream Easy boards by
track plus semaphore budget, then area and ID. The positive control used
the first five boards. To check a wider range after
both runners hit the ceiling, we took the midpoint of each fifth of that
ordering (zero-based index `floor(598q/10)`, q = 1, 3, 5, 7, 9). This second
control used `gpt-5.4-2026-03-05` with a 30,000-token cap. We locked each set
before its first call. Both controls are separate from the Hard200 estimates.

| Control | Runner | Round 1 | Round 2 | Mean ± sample SEM |
|---|---|---:|---:|---:|
| Smallest budgets | Original | 5/5 | 5/5 | 1.00 ± 0.00 |
| Smallest budgets | Harbor | 5/5 | 5/5 | 1.00 ± 0.00 |
| Quintile midpoints | Original | 2/5 | 0/5 | 0.20 ± 0.20 |
| Quintile midpoints | Harbor | 4/5 | 2/5 | 0.60 ± 0.20 |

**Quintile sampling and recovery.** In round 1, four pairs completed on
OpenAI. E-CF0053 returned provider errors; the [resume](https://github.com/2018cx/adapters/actions/runs/52045801736)
and [follow-up](https://github.com/2018cx/adapters/actions/runs/52046115951) returned HTTP 429.
We used AWS Bedrock (us-east-1) for both arms of E-CF0053 and all five pairs
in round 2. The request body changed only in the provider prefix on the
model ID (`openai.gpt-5.4-2026-03-05`). Each pair used the same provider,
prompt, PNG, reasoning effort and token cap. The two-round SEM is descriptive:
round 1 mixes providers and the same boards recur.

**Scoring.** The table uses the first model response in each slot. The
[first Bedrock pair](https://github.com/2018cx/adapters/actions/runs/52048438429) and
[round 2](https://github.com/2018cx/adapters/actions/runs/52049274499) produced 3 empty responses
at the token cap (Length). We count those as unsolved in this diagnostic.
The jobs stopped at their completeness checks. For the empty Harbor response
there is no live verifier reward; the zero is an offline classification.
The other 17 responses have nonempty answers. Of the eight pairs in which
both answers were nonempty, the original solved 2 and Harbor solved 5.

| Round | Board | Original | Harbor |
|---|---|---|---|
| 1 | E-CF0053 | Length | Solved |
| 1 | E-DC0039 | Collision | Solved |
| 1 | E-LG0180 | Solved | Solved |
| 1 | E-SE0185 | Solved | Solved |
| 1 | E-SE0196 | Derailment | Derailment |
| 2 | E-CF0053 | Length | Length |
| 2 | E-DC0039 | Derailment | Derailment |
| 2 | E-LG0180 | Derailment | Solved |
| 2 | E-SE0185 | Derailment | Derailment |
| 2 | E-SE0196 | Derailment | Solved |

**Follow-ups, excluded from scores.** We repeated only the three empty slots
using the same model and settings. The round-1 upstream retry solved the
board. In the [round-2 follow-up](https://github.com/2018cx/adapters/actions/runs/52050003750),
Harbor solved it and both upstream attempts again exhausted the cap.
The recovery job therefore ended without a complete upstream answer.
[All four follow-up receipts](https://github.com/2018cx/adapters/tree/e75b181f689f4405d4ec2b572539eee10cbaad16/railbound-evidence/quintiles-retries)
are separate from the first responses.

**Fixed-answer replay.** The 20 Easy pairs had matching request hashes
within each pair. We ran every first response through both simulators.
They agreed on all 37 nonempty answers (28 solves and 9 failures), including
the full trace hashes, and rejected the three empty strings as invalid JSON.
The independent runs diverged on four quintile pairs, all in Harbor's favor.
Replay checks grading consistency; the gap in generation outcomes remains
unexplained.

[Smallest budgets: run](https://github.com/2018cx/adapters/actions/runs/52041485479) · [Receipts](https://github.com/2018cx/adapters/tree/e75b181f689f4405d4ec2b572539eee10cbaad16/railbound-evidence/easy-52041485479) · [Quintiles: run](https://github.com/2018cx/adapters/actions/runs/52042315915) · [Receipts](https://github.com/2018cx/adapters/tree/e75b181f689f4405d4ec2b572539eee10cbaad16/railbound-evidence/quintiles-first) · [Workflow](https://github.com/2018cx/adapters/blob/119dfc6b8c6e6a2cd0a349f91d6716f11069b1b9/.github/workflows/rail-quintiles.yml)

## Offline replay

From the adapter root, use the upstream and evidence clones in the
[reproduction instructions](../README.md#comparison-with-original-benchmark-parity)
and fresh `tasks/control` and `tasks/spread` directories. The receipts include
the control PNGs because rendering can differ across platforms.

```bash
export PYTHONPATH="$PWD/Railbound_Bench:$PWD/src"
git -C evidence-repo fetch origin experiment/railbound-review-evidence
git -C evidence-repo checkout e75b181f689f4405d4ec2b572539eee10cbaad16 -- railbound-evidence/{easy-52041485479,quintiles-first,quintiles-retries}
base=evidence-repo/railbound-evidence
ln -sfn Railbound_Bench upstream
uv run python checks/positive.py control
uv run python checks/positive.py spread
uv run python checks/check_pilot.py --group control "$base/easy-52041485479" tasks/control Railbound_Bench
uv run python checks/check_pilot.py --group spread --retries "$base/quintiles-retries" "$base/quintiles-first" tasks/spread Railbound_Bench
```

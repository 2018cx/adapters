# OlymMATH-LEAN: revised verifier

[Adapter #167](https://github.com/harbor-index/adapters/pull/167) | [Dataset #420](https://github.com/harbor-framework/harbor-datasets/pull/420) | [Oracle 76/76](https://github.com/2018cx/adapters/actions/runs/52432815407)

Each route received independent whole-proof completions from deepseek-v4.1-flash-1214
(high reasoning, temperature 0.6, 32,768 tokens, no tools). The direct route used
the pinned JSONL and Harbor used the generated instructions. We froze responses
before grading, then replayed each through its own route with the revised verifier.
The Harbor 0.29.0 agent replaced network transport only. All six request hashes
match per task, and all 456 response IDs are distinct. All attempts count,
including 68 direct and 76 Harbor outputs that hit the token limit.
Round 3 split the 76 pairs evenly between two additional endpoints of the
same snapshot. Both arms of each pair used the same endpoint.

| Route | R1 | R2 | R3 | pass@1 (mean ± sample SEM) |
|---|---:|---:|---:|---:|
| Direct | 27/76 | 24/76 | 25/76 | 0.33333333 ± 0.01160417 |
| Harbor | 24/76 | 20/76 | 25/76 | 0.30263158 ± 0.02009902 |

The mean ± SEM intervals overlap. See results_collection/analysis.json for
per-round disagreements. Receipts contain hashes, scores and usage, not proofs.
For fresh calls set OLYMMATH_MODEL=deepseek-v4.1-flash-1214, DEEPSEEK_BASE_URL
(ending in /v1) and DEEPSEEK_API_KEY on the calling host.

[First five pairs](https://github.com/2018cx/adapters/actions/runs/52436794065) | [Rest of R1](https://github.com/2018cx/adapters/actions/runs/52449062374) | [R2](https://github.com/2018cx/adapters/actions/runs/52469723711) | [R3](https://github.com/2018cx/adapters/actions/runs/52469931451)

[Historical GPT-5.4 receipts](https://github.com/2018cx/adapters/tree/521cb8b34865d13c93a2714ab450d7f7e500aa48/adapters/olymmath-lean)
predate the fixes. Original answers were unavailable for regrading.

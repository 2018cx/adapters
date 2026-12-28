# OlymMATH-LEAN: verified subset

[Adapter #167](https://github.com/harbor-index/adapters/pull/167) | [Upstream runner](https://github.com/2018cx/OlymMATH/tree/c1e1c2aee5bafb09bcf77b589c2061b65dbf3a5a/harbor_lean) | [Oracle: 76/76](https://github.com/2018cx/adapters/actions/runs/52245676119)

We used olymmath-lean-whole-proof@0.1.0 and openai.gpt-5.4-2026-03-05 on Bedrock Mantle. Each arm submitted one independent
whole-proof completion per task per round, with medium reasoning, no tools, a
32,768-token output cap and no compiler feedback. Both arms used the same grading
policy. The direct runner read the pinned upstream JSONL. Harbor used generated tasks.

| Side | Round 1 | Round 2 | pass@1 (mean ± sample SEM) |
| --- | --- | --- | --- |
| Direct | 13/76 | 12/76 | 0.16447368 ± 0.00657895 |
| Harbor | 12/76 | 8/76 | 0.13157895 ± 0.02631579 |

Run ranges overlap: True. MSE of paired round rates: 0.0014716066.
The 304 scored receipts cover the same 76 statements on each arm in each round.
Unscored attempts: 0. Receipts include hashes, token usage and scores, not raw proofs.
Each task's four request hashes match. All scored response IDs are distinct.
See results_collection/analysis.json for disagreements by round and side.

Runs: [52250472817](https://github.com/2018cx/adapters/actions/runs/52250472817) | [52251239589](https://github.com/2018cx/adapters/actions/runs/52251239589)

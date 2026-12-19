# OlymMATH: stock CLI, dated model, three paired rounds

Harbor 0.29.0 built-in **mini-swe-agent CLI 2.4.7**, **openai/gpt-5.4-mini-2026-03-17**, low effort, 30 agent steps. The recorded ID is the model requested in the agent configuration. This is an additional experiment, separate from Luna.

| Round | Original score | Harbor score | Matched full prompts | Harbor vs. upstream regrade |
| --- | ---: | ---: | ---: | ---: |
| 1 | 23/40 | 23/40 | 40/40 | 40/40 |
| 2 | 19/40 | 19/40 | 40/40 | 40/40 |
| 3 | 22/40 | 22/40 | 40/40 | 40/40 |

Each arm: 57.5%, 47.5%, 55.0%; mean 53.333333%, sample SEM 3.004626 pp. The observed ranges overlap. Of the 120 independent pairs, both were correct on 52, neither on 44, original only on 12, and Harbor only on 12. All 240 trials reached Submitted. Harbor round 2, olymmath-easy-53-zh, delivered no nonempty answer and scored zero. A second Linux replay of all 240 records (including the empty response) against the generated grader agreed on 240/240. The 40 oracle and 40 blank controls passed.

## Provenance

- [Primary run](https://github.com/2018cx/adapters/actions/runs/50501325371): 11 complete shards, at 74f16ac2db836b50b6439bdc08dea26e14a543dc. Round 2 shard 3 failed in the original arm and produced an empty JSON object. No trial from that shard is counted.
- [Replacement](https://github.com/2018cx/adapters/actions/runs/50502798452): both arms of round 2 shard 3 (10 tasks each) at da408e9c8dd2f8825447bf37c09059499762aeaf. This contingency run was started while the primary shard was stalled, before its failure was known. The only change was the workflow scheduling the two arms in parallel instead of sequentially. Both replacement arms are used together. All preflights are excluded.
- [Adapter](https://github.com/2018cx/adapters/tree/d5fdb0ba32098fcba6f8fb1bfbc2626233d226c9/src/olymmath) and [upstream](https://github.com/RUCAIBox/OlymMATH/tree/94e19ffb8b7b7abe0f10f0015620c2e1eb57bf67). Both arms use Harbor as the common sandbox and CLI launcher, with the same preinstalled agent image and independent sessions. The original arm reads native problems and prompt constants, appends the same delivery contract, disables Harbor verification and scores with the pinned upstream functions. This is a CLI adaptation of upstream inference, not the vLLM driver. The converted arm uses the generated instructions and the separate offline Docker verifier. The CLI writes the answer file itself. See [paired.py](../paired.py), [Dockerfile](../mini.Dockerfile), [workflow](../../.github/workflows/olymmath-b2-matched.yml).
- [Per-answer receipts](receipts), [trial index](trials.csv), [paired outcomes](paired.csv), [independent audit](audit.json). These are answer and scoring records, not raw internal agent trajectories. To recompute the comparison from this checkout, run from the repo root in a clean directory layout: copy b2/evidence/receipts to ./receipts, then run python b2/summary.py. This writes summary.json. Each shard contains 10 IDs in the order defined by the corresponding slice of scope-task-ids.txt (record order within a JSON file can vary).

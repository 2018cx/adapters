# Railbound-Bench Hard200: paired S@1 evidence

Source: https://github.com/liaoyanqing666/Railbound_Bench/tree/fc24a7a51d4ca2647fd8df70bb7400988f44061c
Dataset: https://github.com/harbor-framework/harbor-datasets/pull/413
Runner fork: https://github.com/2018cx/Railbound_Bench/tree/2cab497b2ad0187f11d527d1bb76a3f2c67bd459

Negative control: give each released task the next board's oracle answer in ascending ID order, wrapping around. The upstream validator and each task's grade.py agreed on all 200 rejections (195 illegal edits, three derailments, two semaphore budget violations). See oracle/rotated_negative_control.json. These are verifier tests, not model trials.

The default YAML was checked separately (oracle/config_run.json). An initial environment launch failed before grading because the runner did not see the Compose plugin. With DOCKER_CONFIG pointing to the existing plugin, all 200 succeeded with zero retries. Environment setup failures do not enter model scores.

The Linux Docker Oracle scored 200/200 with Harbor 0.25.0. For paired runs we fixed EH-0001, EH-0011, ..., EH-0191 before observing scores. The first board was run separately and counts in round 1. Only image_rules and the rendered image were passed to the original provider. Each side gets one independent attempt. All retained calls finished normally. No feedback or retries. A separate truncated medium-effort preflight is archived but excluded.

config.yaml (JSON-compatible YAML) records model snapshots, request settings, Actions runs, token usage, percent S@1 and sample SEM across rounds. Trial files are lossless maps from relative artifact paths to their UTF-8 contents. The original and Harbor maps share verified.json for pairing. results_collection gives scores per board. oracle/release.json contains all 200 rewards and verdicts, the job result and terminal output.

For offline replay use the adapter's checks/unpack.py and checks/replay.py with the pinned upstream source and the published parity boards. Use a separate destination for each model. A zero score on both arms has limited statistical power; request hashes and simulator replay provide independent implementation checks.

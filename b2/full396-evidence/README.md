# OlymMATH: 396 tasks, two rounds, two arms

[Run 50771720435](https://github.com/2018cx/adapters/actions/runs/50771720435) at 636867d2aaf7bc74ef6c50873fed8db715fc97fb. The downloaded b2-verified-comparison ZIP (artifact 17432518860) had SHA-256 118672d8c796f35a1dadd338c736cb8bcbb34e8e59af7033bfa268ca674e78cd. All 219 members are included here.

Each round consists of 36 disjoint shards of 11 problems per arm. DNS failures left both arms empty in r1-s23 and r2-s19. Only these jobs were rerun. Two empty model answers on the Harbor side count as failures (r1 hard-41-en, r2 easy-56-en).

From this directory run `python b2/summary.py` to check coverage, unique trials, prompt hashes and Harbor cross-grades, and regenerate summary.json. The original comparison used the adapter from f3026c9. To check the revised grader, use the adapter's local_checks/replay_cli.py with the pinned upstream checkout, freshly generated full task directory, this receipts directory and arguments `full 2`.

# Adapter review labels

The same automation is used in harbor-framework/adapters and harbor-index/adapters.

## People and review quality

Up to two ordinary reviewers review an adapter; XiangningLin, audreina17 (Audrey),
and crystalxyz (Crystal) provide the final gatekeeping and do not count toward that number.
This automation records participation, not review quality or permission to merge.
Final gatekeeping stays manual; any manually maintained final-approval label is preserved.
It does not assign reviewers or copy terminal-bench-science's domain/technical/final slots.

## Automatic labels

- Each eligible PR starts with `first reviewer needed` and `second reviewer needed`.
  The first distinct submission replaces the first label with `first reviewer ✅`.
  The second replaces the other with `second reviewer ✅`. Checks indicate participation only.
- Counts distinct GitHub accounts with submitted reviews, including COMMENTED and DISMISSED,
  excluding PENDING, bots, the PR author, and the three final gatekeepers. Account comparison
  is case-insensitive. Conversation comments, requested reviewers and sheet entries do not count.
- `reviewers: 3+` warns that more than two ordinary people have reviewed; it blocks nothing.
- Non-draft PRs whose titles contain `Ready for Review` anywhere (case-insensitive) and no standalone `WIP` receive
  `waiting on author` if any human's latest decisive review requests changes; otherwise
  `waiting on reviewer`. Gatekeepers' requests for changes also affect the waiting state.
- A subsequent COMMENTED review does not erase an approval/request; APPROVED or DISMISSED
  clears that reviewer's prior request. Other people's outstanding requests still apply.
- WIP, draft, and untagged PRs have all seven managed labels removed.
- These labels do not certify testing, review quality, final approval or merge readiness.
  `waiting on reviewer` can therefore remain after ordinary reviewers approve.

## Operation and installation

Merge the script and both workflows into the default branch of each repository.
Then run **Actions → Review Labels → Run workflow** to label existing open PRs.
The workflow creates any missing labels without changing existing label colors/descriptions.
Review events use a read-only trigger followed by a trusted writer using workflow_run;
PR metadata events also trigger reconciliation. A ten-minute scheduled sweep repairs missed events.
GitHub schedules can be delayed, so this is eventual synchronization, not real-time.

The writer fetches all open PRs and all review pages and recomputes state from the API.
It runs only default-branch code, never checks out or executes PR code, and never consumes
PR-produced artifacts. It needs only the built-in GITHUB_TOKEN, with contents/pull-requests read
and issues write. No personal token or external secrets are needed for labels.
Unrelated labels, comments, reviewers, branch protections and existing review-bot workflows
are left alone. Runs serialize per repository. Close a PR and it is skipped by later sweeps.

The existing Google Sheet remains a separate output. GitHub Actions does not access it.
Install the separately maintained Code.gs in that spreadsheet for automatic reviewer/status
updates every ten minutes. Reviewer entries there must use the same submitted-review rule.
A table entry never creates a GitHub review or label.

Test locally with Node.js 24+: `node --test tests/review-labels.test.cjs`.

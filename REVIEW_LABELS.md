# Adapter review labels

Only open, non-draft PRs containing Ready for Review (case-insensitive) without
a standalone WIP qualify. Other open PRs lose the managed labels.

The first two distinct human reviewers in submission order hold the first and
second slots. Exclude the author, bots, pending reviews, conversation comments
and final reviewers XiangningLin, audreina17 and crystalxyz. Additional people
trigger `reviewers: 3+` without replacing either reviewer.

Each slot starts as needed. A formal comment marks it commented. A checkmark
requires approval. A change request replaces approval. Follow-up comments
preserve decisions. A dismissed review retains the slot with a dismissed label
until the reviewer submits again. Repeat reviews never fill another slot.

Any outstanding human change request takes priority with `waiting on author`.
Otherwise, name the first, second or both existing reviewers still to approve.
Empty slots show only needed. Remove the old waiting on reviewer label.
Once both approve, show
`ready for final review`. Only a subsequent approval by one of the three
final reviewers yields `final review ✅`. A later ordinary reapproval requires
fresh final sign-off. GitHub review states govern approvals across pushes.
Labels do not enforce merge rules or evaluate the content of reviews.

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

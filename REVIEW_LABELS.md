# Adapter review labels

Only open, non-draft PRs containing Ready for Review (case-insensitive) without
a standalone WIP qualify. Other open PRs lose the managed labels.

Show the exact number of distinct non-core reviewers and progress toward two
approvals. Exclude the author, bots, pending reviews, conversation comments and
XiangningLin, audreina17 and crystalxyz. Submitted comments and dismissed
reviews count for participation only. Any two distinct current ordinary approvals
qualify, regardless of submission order. Follow-up comments preserve decisions.

Outstanding change requests override final review. A pending re-request for
every blocker switches the label to waiting for re-review. Ordinary replies do
not clear requests. Final sign-off requires a core approval after the second
qualifying approval. Additional approvals leave the progress at 2/2.

With zero or one non-core reviewer, show the number still needed for two.
With two or three and fewer than two approvals, show "more reviewers needed".
At four or more reviewers or two approvals, show "no more reviewers needed".
This does not change approval requirements or grant extra credit.

Credit remains separate. Previously credited reviews stand. Going forward only
the first two distinct ordinary reviewers qualify for credit. This workflow
does not award credit, reorder the sheet, or change merge protections.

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

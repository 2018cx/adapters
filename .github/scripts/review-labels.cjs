const CORE = new Set(['xiangninglin', 'audreina17', 'crystalxyz']);
const COLORS = {
  "first reviewer needed": "ffe2a8",
  "second reviewer needed": "dcd0ff",
  "first reviewer ✅": "b4ebd2",
  "second reviewer ✅": "aee8eb",
  "reviewers: 3+": "ffb7c8",
  "waiting on author": "ffcca6",
  "waiting on reviewer": "b9defb"
};
const LABELS = Object.keys(COLORS);

function ready(pr) {
  return !pr.draft && /\bready\s+for\s+review\b/i.test(pr.title)
    && !/\bWIP\b/i.test(pr.title);
}

function desiredLabels(pr, reviews) {
  if (!ready(pr)) return [];
  const people = new Set();
  const decisions = new Map();
  for (const review of [...reviews].sort((a, b) => a.id - b.id)) {
    const login = review.user?.login?.toLowerCase();
    if (!login || review.user.type !== 'User' || login === pr.user.login.toLowerCase()
        || review.state === 'PENDING') continue;
    if (!CORE.has(login)) people.add(login);
    // A comment after a decision does not erase it; dismissal does.
    if (['APPROVED', 'CHANGES_REQUESTED', 'DISMISSED'].includes(review.state)) {
      decisions.set(login, review.state);
    }
  }
  const result = [
    people.size >= 1 ? 'first reviewer ✅' : 'first reviewer needed',
    people.size >= 2 ? 'second reviewer ✅' : 'second reviewer needed',
  ];
  if (people.size > 2) result.push('reviewers: 3+');
  result.push([...decisions.values()].includes('CHANGES_REQUESTED')
    ? 'waiting on author' : 'waiting on reviewer');
  return result;
}

async function sync({github, context}) {
  const repo = context.repo;
  const labels = await github.paginate(github.rest.issues.listLabelsForRepo, {...repo, per_page: 100});
  for (const name of LABELS) {
    if (!labels.some(label => label.name === name)) {
      await github.rest.issues.createLabel({...repo, name,
        color: COLORS[name],
        description: !name.startsWith('waiting')
          ? 'Distinct submitted human reviewers, excluding author and final gatekeepers; not a quality score.'
          : 'Review workflow waiting state; not an approval or quality score.'});
    }
  }
  const pulls = await github.paginate(github.rest.pulls.list, {...repo, state: 'open', per_page: 100});
  for (const pull of pulls) {
    const reviews = ready(pull) ? await github.paginate(github.rest.pulls.listReviews,
      {...repo, pull_number: pull.number, per_page: 100}) : [];
    // Use the open-PR snapshot to keep ten-minute sweeps within API quotas.
    const pr = pull;
    const desired = desiredLabels(pr, reviews);
    const current = pr.labels.map(label => label.name);
    for (const name of LABELS.filter(name => current.includes(name) && !desired.includes(name))) {
      try {
        await github.rest.issues.removeLabel({...repo, issue_number: pr.number, name});
      } catch (error) { if (error.status !== 404) throw error; }
    }
    const missing = desired.filter(name => !current.includes(name));
    if (missing.length) await github.rest.issues.addLabels({...repo, issue_number: pr.number, labels: missing});
  }
}
module.exports = {desiredLabels, sync};

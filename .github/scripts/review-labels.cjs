const CORE = new Set(['xiangninglin', 'audreina17', 'crystalxyz']);
const COUNTS = ['reviewers: 0', 'reviewers: 1', 'reviewers: 2', 'reviewers: 3', 'reviewers: 4+'];
const WAITING = ['waiting on author', 'waiting on reviewer'];
const LABELS = [...COUNTS, ...WAITING];

function desiredLabels(pr, reviews) {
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
  const result = [COUNTS[Math.min(people.size, 4)]];
  const ready = !pr.draft && /^\s*\[\s*ready\s+(for|to)\s+review\s*\]/i.test(pr.title);
  if (ready) result.push([...decisions.values()].includes('CHANGES_REQUESTED')
    ? 'waiting on author' : 'waiting on reviewer');
  return result;
}

async function sync({github, context}) {
  const repo = context.repo;
  const labels = await github.paginate(github.rest.issues.listLabelsForRepo, {...repo, per_page: 100});
  for (const name of LABELS) {
    if (!labels.some(label => label.name === name)) {
      await github.rest.issues.createLabel({...repo, name,
        color: name === 'reviewers: 4+' ? 'd73a4a' : name.startsWith('reviewers:') ? 'd4c5f9' : '008b95',
        description: name.startsWith('reviewers:')
          ? 'Distinct submitted human reviewers, excluding author and final gatekeepers; not a quality score.'
          : 'Review workflow waiting state; not an approval or quality score.'});
    }
  }
  const pulls = await github.paginate(github.rest.pulls.list, {...repo, state: 'open', per_page: 100});
  for (const pull of pulls) {
    const reviews = await github.paginate(github.rest.pulls.listReviews,
      {...repo, pull_number: pull.number, per_page: 100});
    // Read current metadata after fetching reviews; preserve unrelated labels.
    const {data: pr} = await github.rest.pulls.get({...repo, pull_number: pull.number});
    if (pr.state !== 'open') continue;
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

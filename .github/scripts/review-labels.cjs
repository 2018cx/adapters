const CORE = new Set(['xiangninglin', 'audreina17', 'crystalxyz']);
const COLORS = {
  "first reviewer needed": "ffe49e",
  "first reviewer commented": "b6dbff",
  "first reviewer requested changes": "ffb895",
  "first reviewer ✅": "a6eaca",
  "first reviewer dismissed": "d7dee8",
  "second reviewer needed": "ddc6ff",
  "second reviewer commented": "a7eaef",
  "second reviewer requested changes": "ffb6ce",
  "second reviewer ✅": "cdeb9f",
  "second reviewer dismissed": "e6d4c3",
  "waiting for first reviewer to approve": "c5cdfc",
  "waiting for second reviewer to approve": "f6c9de",
  "waiting for both reviewers to approve": "bfdce0",
  "waiting on author": "ffd4ac",
  "ready for final review": "f4c6f3",
  "final review ✅": "84dbbb",
  "reviewers: 3+": "f99faa"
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
  const ordered = [...reviews].sort((a, b) =>
    (a.submitted_at || '').localeCompare(b.submitted_at || '') || a.id - b.id);
  for (const [index, review] of ordered.entries()) {
    const login = review.user?.login?.toLowerCase();
    if (!login || review.user.type !== 'User' || login === pr.user.login.toLowerCase()
        || review.state === 'PENDING') continue;
    if (!CORE.has(login)) people.add(login);
    // Follow-up comments preserve a decision. Dismissal invalidates it.
    const previous = decisions.get(login);
    if (review.state === 'COMMENTED' && previous && previous.state !== 'DISMISSED') continue;
    decisions.set(login, {state: review.state, index});
  }
  const slots = [...people].slice(0, 2).map(login => decisions.get(login));
  const suffix = {COMMENTED: 'commented', APPROVED: '✅',
    CHANGES_REQUESTED: 'requested changes', DISMISSED: 'dismissed'};
  const result = ['first', 'second'].map((position, i) =>
    position + ' reviewer ' + (suffix[slots[i]?.state] || 'needed'));
  if (people.size > 2) result.push('reviewers: 3+');
  if ([...decisions.values()].some(d => d.state === 'CHANGES_REQUESTED')) {
    result.push('waiting on author');
  } else if (slots.length === 2 && slots.every(d => d.state === 'APPROVED')) {
    const lastApproval = Math.max(...slots.map(d => d.index));
    const signedOff = [...CORE].some(login => {
      const decision = decisions.get(login);
      return decision?.state === 'APPROVED' && decision.index > lastApproval;
    });
    result.push(signedOff ? 'final review ✅' : 'ready for final review');
  } else if (slots.length === 2) {
    if (slots[0].state === 'APPROVED') result.push('waiting for second reviewer to approve');
    else if (slots[1].state === 'APPROVED') result.push('waiting for first reviewer to approve');
    else result.push('waiting for both reviewers to approve');
  } else if (slots.length && slots[0].state !== 'APPROVED') {
    result.push('waiting for first reviewer to approve');
  }
  return result;
}

async function sync({github, context}) {
  const repo = context.repo;
  const labels = await github.paginate(github.rest.issues.listLabelsForRepo, {...repo, per_page: 100});
  for (const name of LABELS) {
    if (!labels.some(label => label.name === name)) {
      await github.rest.issues.createLabel({...repo, name,
        color: COLORS[name],
        description: 'Adapter review progress based on formal GitHub reviews. Checks indicate approval.'});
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
    for (const name of [...LABELS, 'waiting on reviewer'].filter(name => current.includes(name) && !desired.includes(name))) {
      try {
        await github.rest.issues.removeLabel({...repo, issue_number: pr.number, name});
      } catch (error) { if (error.status !== 404) throw error; }
    }
    const missing = desired.filter(name => !current.includes(name));
    if (missing.length) await github.rest.issues.addLabels({...repo, issue_number: pr.number, labels: missing});
  }
}
module.exports = {desiredLabels, sync};

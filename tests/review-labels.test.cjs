const {test} = require('node:test');
const assert = require('node:assert/strict');
const {desiredLabels} = require('../.github/scripts/review-labels.cjs');
const pr = {user: {login: 'author'}, title: '[Ready for Review] Adapter', draft: false};
const review = (login, state = 'COMMENTED', id = 1, type = 'User') => ({id, state, user: {login, type}});
test('counts distinct submitted humans, excluding core, author, bots and pending', () => {
  assert.deepEqual(desiredLabels(pr, [review('alice'), review('ALICE', 'APPROVED', 2),
    review('XiangningLin'), review('Audreina17'), review('crystalxyz'), review('author'),
    review('bot', 'APPROVED', 3, 'Bot'), review('bob', 'PENDING')]),
  ['first reviewer ✅', 'second reviewer needed', 'waiting on reviewer']);
});
test('two and overflow are distinct, including reviewers whose review was dismissed', () => {
  assert.equal(desiredLabels(pr, ['a','b'].map(x => review(x)))[1], 'second reviewer ✅');
  assert.equal(desiredLabels(pr, ['a','b','c'].map(x => review(x)))[2], 'reviewers: 3+');
  assert.equal(desiredLabels(pr, ['a','b','c','d'].map(x => review(x, 'DISMISSED')))[2], 'reviewers: 3+');
});
test('comments preserve requests; approval or dismissal clears that reviewer request', () => {
  const changes = review('a', 'CHANGES_REQUESTED', 1);
  assert.equal(desiredLabels(pr, [changes, review('a', 'COMMENTED', 2)]).at(-1), 'waiting on author');
  for (const state of ['APPROVED', 'DISMISSED']) {
    assert.equal(desiredLabels(pr, [changes, review('a', state, 2)]).at(-1), 'waiting on reviewer');
  }
  assert.equal(desiredLabels(pr, [review('crystalxyz', 'CHANGES_REQUESTED')]).at(-1), 'waiting on author');
});
test('only ready titles receive labels; approvals never imply final pass', () => {
  for (const title of ['Adapter', '[WIP] Ready for Review', '[Ready to Review]']) {
    assert.deepEqual(desiredLabels({...pr, title}, [review('a')]), []);
  }
  assert.deepEqual(desiredLabels({...pr, title: 'Adapter [READY FOR REVIEW]'}, []),
    ['first reviewer needed', 'second reviewer needed', 'waiting on reviewer']);
  assert.deepEqual(desiredLabels({...pr, draft: true}, []), []);
  assert.deepEqual(desiredLabels({...pr, title: '[WIP] Adapter'}, []), []);
  assert.deepEqual(desiredLabels(pr, ['a','b','crystalxyz'].map(x => review(x, 'APPROVED'))),
    ['first reviewer ✅', 'second reviewer ✅', 'waiting on reviewer']);
});

test('sync paginates reviews, removes only managed labels and leaves unchanged labels alone', async () => {
  const {sync} = require('../.github/scripts/review-labels.cjs');
  const calls = [];
  const api = {
    issues: {listLabelsForRepo: 'labels', createLabel: async x => calls.push(['create', x.name]),
      removeLabel: async x => calls.push(['remove', x.name]),
      addLabels: async x => calls.push(['add', ...x.labels])},
    pulls: {list: 'pulls', listReviews: 'reviews', get: async () => ({data: {...pr, state: 'open',
      number: 7, labels: [{name: 'documentation'}, {name: 'second reviewer needed'}, {name: 'first reviewer needed'}, {name: 'waiting on reviewer'}]}})},
  };
  const github = {rest: api, paginate: async (method, args) => {
    assert.equal(args.per_page, 100);
    if (method === 'labels') return ['first reviewer needed','second reviewer needed','first reviewer ✅','second reviewer ✅','reviewers: 3+','waiting on author','waiting on reviewer'].map(name => ({name}));
    if (method === 'pulls') return [{...pr, state: 'open', number: 7, labels: [{name: 'documentation'}, {name: 'second reviewer needed'}, {name: 'first reviewer needed'}, {name: 'waiting on reviewer'}]}];
    return [review('a', 'CHANGES_REQUESTED')];
  }};
  await sync({github, context: {repo: {owner: 'owner', repo: 'repo'}}});
  assert.deepEqual(calls, [['remove', 'first reviewer needed'], ['remove', 'waiting on reviewer'],
    ['add', 'first reviewer ✅', 'waiting on author']]);
});

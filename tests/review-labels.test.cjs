const {test} = require('node:test');
const assert = require('node:assert/strict');
const {desiredLabels} = require('../.github/scripts/review-labels.cjs');
const pr = {user: {login: 'author'}, title: '[Ready for Review] Adapter', draft: false};
const review = (login, state = 'COMMENTED', id = 1, type = 'User') => ({id, state, user: {login, type}});
const labels = (...reviews) => desiredLabels(pr, reviews);
const a = review('a', 'APPROVED', 1);
const b = review('b', 'APPROVED', 2);
const final = review('XiangningLin', 'APPROVED', 3);
test('only distinct submitted ordinary reviewers fill slots', () => {
  assert.deepEqual(labels(review('author'), review('bot','APPROVED',1,'Bot'),
    review('audreina17'), review('crystalxyz'), final, review('x','PENDING')),
    ['first reviewer needed','second reviewer needed']);
  assert.deepEqual(labels(review('a'),review('A','COMMENTED',2)),
    ['first reviewer commented','second reviewer needed','waiting for first reviewer to approve']);
});
test('submission order wins over draft creation, overflow cannot substitute', () => {
  assert.deepEqual(labels({...a,submitted_at:'2026-02-02'},
    {...review('b','COMMENTED',2),submitted_at:'2026-02-01'},
    {...review('c','APPROVED',3),submitted_at:'2026-02-03'}),
    ['first reviewer commented','second reviewer ✅','reviewers: 3+','waiting for first reviewer to approve']);
});
test('final approval must follow both ordinary approvals', () => {
  assert.equal(labels(a,b,{...final,id:0}).at(-1),'ready for final review');
  assert.deepEqual(labels(a,b,final),['first reviewer ✅','second reviewer ✅','final review ✅']);
  assert.equal(labels(a,b,final,review('a','DISMISSED',4))[0],'first reviewer dismissed');
  assert.equal(labels(a,b,final,review('a','APPROVED',5)).at(-1),'ready for final review');
});
test('changes block sign-off and comments preserve decisions', () => {
  const change = review('b','CHANGES_REQUESTED',4);
  assert.deepEqual(labels(a,b,final,change,review('b','COMMENTED',5)),
    ['first reviewer ✅','second reviewer requested changes','waiting on author']);
  assert.equal(labels(a,b,final,change,review('b','APPROVED',6)).at(-1),'ready for final review');
  assert.equal(labels(a,b,final,review('crystalxyz','CHANGES_REQUESTED',4)).at(-1),'waiting on author');
});
test('skip WIP, untagged and draft PRs', () => {
  for (const title of ['Adapter','[WIP] Ready for Review','[Ready to Review]'])
    assert.deepEqual(desiredLabels({...pr,title},[a,b]),[]);
  assert.deepEqual(desiredLabels({...pr,draft:true},[a]),[]);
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
    if (method === 'labels') return [];
    if (method === 'pulls') return [{...pr, state: 'open', number: 7, labels: [{name: 'documentation'}, {name: 'second reviewer needed'}, {name: 'first reviewer needed'}, {name: 'waiting on reviewer'}]}];
    return [review('a', 'CHANGES_REQUESTED')];
  }};
  await sync({github, context: {repo: {owner: 'owner', repo: 'repo'}}});
  assert.deepEqual(calls.filter(c => c[0] !== 'create'), [['remove', 'first reviewer needed'], ['remove', 'waiting on reviewer'],
    ['add', 'first reviewer requested changes', 'waiting on author']]);
});

test('only ready PRs fetch reviews and gain labels, WIP loses stale managed labels', async () => {
  const {sync} = require('../.github/scripts/review-labels.cjs');
  const calls = [];
  const pulls = ['[Ready for Review] A', 'B [READY FOR REVIEW]', '[WIP] Ready for Review',
    'No tag', '[Ready for Review] draft', '[Ready to Review]'].map((title, i) => ({
      ...pr, title, number: i + 1, draft: i === 4,
      labels: i === 2 ? [{name: 'first reviewer ✅'}, {name: 'documentation'}] : [],
    }));
  const github = {
    rest: {
      pulls: {list: 'pulls', listReviews: 'reviews'},
      issues: {
        listLabelsForRepo: 'labels', createLabel: async () => {},
        removeLabel: async x => calls.push(['remove', x.issue_number, x.name]),
        addLabels: async x => calls.push(['add', x.issue_number]),
      },
    },
    paginate: async (method, args) => {
      if (method === 'pulls') return pulls;
      if (method === 'reviews') calls.push(['read', args.pull_number]);
      return [];
    },
  };
  await sync({github, context: {repo: {owner: 'owner', repo: 'repo'}}});
  assert.deepEqual(calls, [['read', 1], ['add', 1], ['read', 2], ['add', 2],
    ['remove', 3, 'first reviewer ✅']]);
});

test('approval waits name only occupied, outstanding slots', () => {
  assert.equal(labels(review('a'), review('b')).at(-1), 'waiting for both reviewers to approve');
  assert.equal(labels(a, review('b')).at(-1), 'waiting for second reviewer to approve');
  assert.equal(labels(review('a'), b).at(-1), 'waiting for first reviewer to approve');
  assert.deepEqual(labels(a), ['first reviewer ✅', 'second reviewer needed']);
});

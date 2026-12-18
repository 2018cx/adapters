const {test} = require('node:test');
const assert = require('node:assert/strict');
const {desiredLabels} = require('../.github/scripts/review-labels.cjs');
const pr = {user: {login: 'author'}, title: '[Ready for Review] Adapter', draft: false};
const review = (login, state = 'COMMENTED', id = 1, type = 'User') => ({id, state, user: {login, type}});
const labels = (...reviews) => desiredLabels(pr, reviews);
const a = review('a', 'APPROVED', 1);
const b = review('b', 'APPROVED', 2);
const final = review('XiangningLin', 'APPROVED', 3);
test('any three distinct approvals qualify, credit order is irrelevant', () => {
  const five = [review('x'),review('y'),a,review('z','APPROVED',2),b];
  assert.deepEqual(labels(...five), ['5 reviewers','3/3 approved ✅','no more reviewers needed','ready for final review']);
  assert.equal(labels(...five,final,review('x','APPROVED',4)).at(-1),'final review ✅');
  assert.equal(labels(...five,{...final,id:0}).at(-1),'ready for final review');
});
test('deduplicate users, exclude author, core, pending and bots', () => {
  assert.deepEqual(labels(a,review('A','APPROVED',2),final,review('crystalxyz'),
    review('audreina17'),review('author'),review('bot','APPROVED',3,'Bot'),review('x','PENDING')),
    ['1 reviewer','1/3 approved','2 reviewers needed']);
  assert.deepEqual(labels(),['0 reviewers','0/3 approved','3 reviewers needed']);
  assert.deepEqual(labels(...Array.from('abcdefg',x=>review(x))),['7 reviewers','0/3 approved','no more reviewers needed']);
});
test('a change request blocks even with three approvals until resolved', () => {
  const reviews=[a,b,review('d','APPROVED',3),review('c','CHANGES_REQUESTED',4),review('c','COMMENTED',5)];
  assert.equal(labels(...reviews).at(-1),'waiting on author');
  assert.equal(desiredLabels({...pr,requested_reviewers:[{login:'C'}]},reviews).at(-1),'waiting for re-review');
  assert.equal(labels(...reviews,review('c','APPROVED',6)).at(-1),'ready for final review');
  assert.deepEqual(labels(a,b,final,review('a','DISMISSED',5)),['2 reviewers','1/3 approved','1 reviewer needed']);
});
test('migration preserves unrelated labels', () => {
  const {managed} = require('../.github/scripts/review-labels.cjs');
  for (const name of ['first reviewer ✅','second reviewer commented','reviewers: 3+',
    'waiting for both reviewers to approve','7 reviewers','0/2 approved','1/2 approved','2/2 approved ✅','more reviewers needed']) assert.ok(managed(name));
  assert.ok(!managed('documentation'));
});
test('skip WIP, untagged and draft PRs', () => {
  for (const title of ['Adapter','[WIP] Ready for Review','[Ready to Review]'])
    assert.deepEqual(desiredLabels({...pr,title},[a,b]),[]);
  assert.deepEqual(desiredLabels({...pr,draft:true},[a]),[]);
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


test('three reviewers stop recruitment at every approval level', () => {
  assert.deepEqual(labels(a,b), ['2 reviewers','2/3 approved','1 reviewer needed']);
  for (let i = 0; i <= 3; i++) {
    const reviews = ['a','b','c'].map((name,k) => review(name,k<i?'APPROVED':'COMMENTED',k+1));
    const result = labels(...reviews, review('C','COMMENTED',5));
    assert.equal(result[2], 'no more reviewers needed');
    assert.equal(result.includes('ready for final review'), i === 3);
  }
  assert.equal(labels(a,b,final,review('c','APPROVED',4)).at(-1),'ready for final review');
  assert.equal(labels(a,b,review('c','APPROVED',4),review('c','DISMISSED',5))[1],'2/3 approved');
});

test('conversation refresh reads submitted reviews only and ignores issues and closed PRs', async () => {
  const {sync} = require('../.github/scripts/review-labels.cjs');
  const writes = [];
  const github = {
    rest: {
      pulls: {get: async ({pull_number}) => ({data: {...pr, number: pull_number,
        state: pull_number === 9 ? 'closed' : 'open', labels: []}}), listReviews: 'reviews'},
      issues: {listLabelsForRepo: 'labels', createLabel: async () => {},
        addLabels: async x => writes.push([x.issue_number, x.labels])},
    },
    paginate: async method => {
      assert.ok(['reviews','labels'].includes(method));
      return method === 'reviews' ? [a] : [];
    },
  };
  for (const issue of [{number: 7}, {number: 8, pull_request: {}}, {number: 9, pull_request: {}}]) {
    await sync({github, context: {repo: {}, eventName: 'issue_comment',
      payload: {issue, comment: {user: {login: 'other'}, body: 'approved'}}}});
  }
  assert.deepEqual(writes, [[8, labels(a)]]);
});

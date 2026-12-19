"""Require exactly three independent matched rounds, without selecting best runs."""
import json
import statistics
import math
from pathlib import Path

ids = (Path('src/olymmath/scope-task-ids.txt')).read_text().splitlines()
trials = set()
prompts = {}
summary = {}
for arm in ('original', 'harbor'):
    runs = []
    delivered = []
    for r in (1,2,3):
        records = {}
        for f in Path('receipts').glob(f'b2-r{r}-s*/{arm}.json'):
            for uid, row in json.loads(f.read_text()).items():
                assert row['round'] == r and row['arm'] == arm and uid not in records
                assert row['trial_id'] not in trials and row['trial_id'] != 'None'
                assert row['score'] in (0, 1)
                assert row['delivered'] or row['score'] == 0
                assert row['requested_model']=='gpt-5.4-mini-2026-03-17'
                assert row['agent']['name']=='mini-swe-agent' and '2.4.7' in row['agent']['version']
                assert row['artifact_status'] and set(row['artifact_status']) <= {'ok','empty'}
                if row['delivered']:
                    assert 'ok' in row['artifact_status']
                if arm == 'harbor':
                    assert row['score'] == row['reward'] == row['native_score']
                trials.add(row['trial_id'])
                assert prompts.setdefault(uid,row['prompt_sha256']) == row['prompt_sha256']
                records[uid] = row
        assert set(records) == set(ids), (arm, r, set(ids)-set(records))
        runs.append(sum(x['score'] for x in records.values()))
        delivered.append(sum(x['delivered'] for x in records.values()))
    percentages = [x * 100 / len(ids) for x in runs]
    summary[arm] = dict(correct=runs, delivered=delivered, percentages=percentages,
                        mean=statistics.mean(percentages),
                        sem=statistics.stdev(percentages)/math.sqrt(3))
a, b = [summary[k]['percentages'] for k in ('original','harbor')]
summary.update(n_trials=len(trials), task_count=len(ids),
               overlap=max(min(a),min(b)) <= min(max(a),max(b)))
print(json.dumps(summary,indent=2))
Path('summary.json').write_text(json.dumps(summary,indent=2))

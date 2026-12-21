"""Independent upstream prompt and grader using the stock mini-swe-agent CLI."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from math_verify import parse, verify
from olymmath.adapter import OlymMathAdapter

MODEL = 'gpt-5.4-mini-2026-03-17'
VERSION = '2.4.7'
ROOT = Path('src/olymmath')
UP = Path('upstream')
IDS = sorted(r.task_id for r in OlymMathAdapter(Path('converted'), UP).full_rows())
assert len(IDS) == len(set(IDS)) == 396
ROUND = int(os.environ['ROUND'])
SHARD = int(os.environ['SHARD'])
SIZE = 11
KEYS = IDS[SIZE*SHARD:SIZE*(SHARD+1)]
assert len(KEYS) == SIZE
OUT = Path('evidence')
OUT.mkdir(exist_ok=True)
SOURCE = (UP / 'local_tester.py').read_text()
raw = {}
for source in (UP / 'data').glob('OlymMATH-*.jsonl'):
    for line in source.read_text().splitlines():
        row = json.loads(line)
        raw[row['unique_id'].lower()] = row

# Read directly from the pinned native release, without importing vLLM.
native = {'re': re}
for node in ast.parse(SOURCE).body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('PROMPT_EN','PROMPT_CN'):
        native[node.targets[0].id] = ast.literal_eval(node.value)
    if isinstance(node, ast.FunctionDef) and node.name in ('extract_boxed','string_compare_answers','format_for_math_verify'):
        exec(ast.get_source_segment(SOURCE, node), native)


def original_grade(uid, response):
    boxes = native['extract_boxed'](response)
    last = boxes[-1] if boxes else ''
    gold = raw[uid]['answer']
    fmt = native['format_for_math_verify']
    try:
        return int(bool(verify(parse(fmt(gold)), parse(fmt(last)))))
    except Exception:
        try:
            return int(bool(native['string_compare_answers'](last, gold)))
        except Exception:
            return 0


def prepare():
    adapter = OlymMathAdapter(Path('converted'), UP)
    assert set(IDS) == set(raw) - {f'olymmath-{p}-{l}' for p in ('easy-29','hard-96') for l in ('en','zh')}
    assert adapter.run(split='full', task_ids=KEYS) == (SIZE, 0)
    (OUT / 'scope.txt').write_text('\n'.join(IDS))
    for uid in KEYS:
        # Both arms require the agent itself to deliver the response file.
        en = uid.endswith('-en')
        suffix = ('Write your complete response to /logs/artifacts/answer.txt.'
                  if en else '请将完整回答写入 /logs/artifacts/answer.txt。')
        prompt = native['PROMPT_EN' if en else 'PROMPT_CN'] + raw[uid]['problem'] + '\n\n' + suffix + '\n'
        direct = Path('direct') / uid
        direct.mkdir(parents=True)
        (direct / 'instruction.md').write_text(prompt)
        assert (Path('converted') / uid / 'instruction.md').read_bytes() == prompt.encode()
        # Share the container and resource policy only. No adapter solution, keys or tests.
        template = ROOT / 'src/olymmath/task-template'
        shutil.copytree(template / 'environment', direct / 'environment')
        for task in (direct, Path('converted') / uid):
            shutil.copyfile('b2/mini.Dockerfile', task / 'environment/Dockerfile')
        policy = (template / 'task.toml').read_text().split('[verifier]')[0]
        (direct / 'task.toml').write_text(policy.replace('olymmath/template', 'native/' + uid))


def collect(arm):
    rows = {}
    base = Path('direct' if arm == 'original' else 'converted')
    for f in Path('jobs', arm).glob('*/*/result.json'):
        result = json.loads(f.read_text())
        uid = result['task_name'].split('/')[-1]
        assert uid in KEYS and uid not in rows
        exc = result.get('exception_info')
        if exc:
            print(uid, exc['exception_type'], flush=True)
            log = f.parent / 'agent/mini-swe-agent.txt'
            if log.exists():
                text = log.read_text(errors='replace')
                tags = re.findall(r'(?i)unauthorized|bad request|unknown model|invalid_request_error|not supported|unexpected status [0-9]+|failed to connect|connection refused|insufficient_quota|network is unreachable|dns error|certificate|timed out|invalid_api_key|rate_limit_exceeded|reconnecting|no such file|model_not_found|error sending request|unsupported_parameter|stream disconnected|invalid model|websocket|permission denied|connection reset|not found|proxy error|invalid value|forbidden|access denied|authentication|retrying|request timeout|turn.failed|quota exceeded|not allowed|not available|connection closed|could not resolve|unsupported country|unsupported_country_region_territory|model is not|server error|name resolution|failed to lookup|error code: [A-Za-z0-9_]+', text)
                print('diagnostic categories', tags[-24:])
                for line in text.splitlines():
                    if line.startswith('{"type":"error"'):
                        msg=json.loads(line).get('error',{}).get('data',{}).get('message','')
                        print(re.sub('[A-Za-z0-9_-]{32,}', '[redacted]', msg.replace(os.environ['OPENAI_API_KEY'],'***'))[:380])
            continue
        info = result['agent_info']
        assert info['name'] == 'mini-swe-agent' and VERSION in info['version'], info
        assert (info.get('model_info') or {}).get('name', '').split('/')[-1] == MODEL, info
        manifest = json.loads((f.parent / 'artifacts/manifest.json').read_text())
        log = f.parent / 'agent/mini-swe-agent.trajectory.json'
        tr = json.loads(log.read_text())
        status = tr['info'].get('exit_status')
        print(uid, 'steps', len(tr['messages']), 'status', status)
        assert manifest and all(entry['status'] in ('ok', 'empty') for entry in manifest), uid
        answer = f.parent / 'artifacts/logs/artifacts/answer.txt'
        response = answer.read_text(encoding='utf-8-sig', errors='replace') if answer.is_file() else ''
        if not response.strip():
            print(uid, 'missing delivery', flush=True)
        score = original_grade(uid, response)
        reward = ((result.get('verifier_result') or {}).get('rewards') or {}).get('reward')
        if arm == 'harbor':
            assert reward in (0,1) and reward == score, (uid, reward, score)
        else:
            assert reward is None
        usage = result.get('agent_result') or {}
        rows[uid] = dict(task=uid, arm=arm, round=ROUND, shard=SHARD, agent=info,
                         requested_model=MODEL, version=VERSION, effort='low',
                         prompt_sha256=hashlib.sha256((base / uid / 'instruction.md').read_bytes()).hexdigest(),
                         response=response, native_score=score, reward=reward, score=score,
                         artifact_status=[entry['status'] for entry in manifest],
                         agent_execution=result.get('agent_execution'),
                         verifier_environment_mode=result.get('verifier_environment_mode'),
                         answer_path=str(answer.relative_to(f.parent)) if answer.is_file() else None,
                         delivered=bool(response.strip()), exit_status=status, steps=len(tr['messages']),
                         task_checksum=result['task_checksum'], adapter='f3026c9ca924d23cb93d8329187154a9526f6d62',
                         workflow_commit=os.environ['GITHUB_SHA'],
                         trial_id=str(result.get('id')), start=result.get('started_at'), end=result.get('finished_at'),
                         usage={k:usage.get(k) for k in ('n_input_tokens','n_output_tokens','n_cache_tokens')})
    (OUT / (arm+'.json')).write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print(arm, len(rows), 'completed', sum(r['score'] for r in rows.values()), 'correct', flush=True)
    assert set(rows) == set(KEYS)


def run(arm):
    # Use Harbor as the common Docker/CLI launcher. Only the converted arm
    # uses the adapter or its Docker verifier. Both get separate fresh jobs.
    args = ['harbor','run','-p','direct' if arm == 'original' else 'converted',
            '-a','mini-swe-agent','-m','openai/'+MODEL,'--ak','version='+VERSION,
            '--ak','reasoning_effort=low','--ak','skip_install=true',
            '--ak','config='+json.dumps({'model':{'model_kwargs':{'drop_params':True}},
                                        'agent':{'step_limit':30}}),
            '--allow-agent-host','api.openai.com','--max-retries','0',
            '--n-concurrent','4','--jobs-dir','jobs/'+arm]
    if arm == 'original':
        args.append('--disable-verification')
    proc = subprocess.run(args)
    collect(arm)
    proc.check_returncode()


if __name__ == '__main__':
    if sys.argv[1] == 'prepare':
        prepare()
    else:
        run(sys.argv[1])

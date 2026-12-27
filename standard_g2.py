"""One standard Harbor Codex trial per task; publish only redacted diagnostics."""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys
from braillebench.adapter import PIN, rows, materialize
from braillebench.vision import MODEL

ids = [f"grade-2-{k}" for k in sorted(PIN["images"],key=int)]
shard = int(os.environ["SHARD"])
assert len(ids)==44 and 0<=shard<=6
names=ids[:1] if not shard else ids[shard::6]
root=Path("tasks")
out=Path("receipts")
version="0.118.0"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def prepare():
    labels=rows(None)
    root.mkdir()
    for name in names:
        materialize(root,None,name,labels[name],False)
        t=root/name/"task.toml"
        assert t.read_text().count('allowed_hosts = []')==1
        t.write_text(t.read_text().replace('allowed_hosts = []','allowed_hosts = ["api.openai.com"]'))
        d=root/name/"environment/Dockerfile"
        base=d.read_text()
        assert 'COPY image.png' in base
        d.write_text(f"""FROM node:22-bookworm-slim AS builder
RUN npm install -g @openai/codex@{version} && cp "$(find /usr/local/lib/node_modules -type f -name codex | head -1)" /codex && /codex --version
{base.split("COPY image.png")[0]}COPY --from=builder /codex /usr/local/bin/codex
RUN codex --version
COPY image.png /workspace/image.png
""")
        assert sha((d.parent/"image.png").read_bytes())==PIN["images"][name.split("-")[-1]]
    print("Selected",names)
    subprocess.run(["docker","build","-q",str(root/names[0]/"environment")],check=True)

def run():
    assert os.environ.get("OPENAI_API_KEY")
    args=["harbor","run","-p",str(root.resolve()),"-a","codex","-m","openai/"+MODEL,
          "--agent-kwarg","version="+version,"--agent-kwarg","reasoning_effort=medium",
          "--agent-kwarg","reasoning_summary=none","--agent-kwarg","web_search=disabled",
          "-e","docker","-n","2","--job-name","cli","--max-retries","0"]
    p=subprocess.run(args,capture_output=True,text=True)
    print("CLI exit",p.returncode)
    if p.returncode:
        print("Diagnostics",re.findall(r"(?:[A-Za-z]+Error|[A-Za-z]+Exception|No such option|Invalid value|not supported)",p.stdout+p.stderr)[-10:])

def audit():
    assert not os.environ.get("OPENAI_API_KEY")
    out.mkdir()
    done=set()
    for f in sorted(Path("jobs/cli").glob("*/result.json")):
        r=json.loads(f.read_bytes())
        name=r["task_name"].split("/")[-1]
        assert name in names and name not in done
        path=f.parent
        err=r.get("exception_info")
        log=path/"agent/codex.txt"
        text=log.read_text(errors="replace") if log.exists() else ""
        if err or '"turn.completed"' not in text:
            info=str(err)+text[-3000:]
            words=re.findall(r"(?i)\b(?:[a-z]+Error|[a-z]+Exception|[45]\d\d|invalid_request_error|insufficient_quota|organization|must|verified|verify|billing|encrypted|reasoning|summary|stream|free|credit|inference|supported|unsupported|parameter|invalid|tier|access|requires?|denied|status|model|permission|blocked|enabled|network|dns|proxy|resolve|api|tls|timeout|connect|certificate|failed|not|key|install|file|found|read|write|quota|error|version|codex|command|auth)\b",info)
            print("Invalid",name,err.get("exception_type") if err else "Missing completed turn",words[-75:])
            continue
        assert r["agent_info"]["name"]=="codex" and r["verifier_environment_mode"]=="separate"
        score=r["verifier_result"]["rewards"]["reward"]
        assert score in (0,1) and float((path/"verifier/reward.txt").read_text())==score
        ans=path/"artifacts/logs/artifacts/answer.txt"
        data=ans.read_bytes() if ans.is_file() else None
        key=(root/name/"tests/target.txt").read_bytes()
        assert int(data in (key,key+b"\\n",key+b"\\r\\n"))==score
        usage=[]
        for line in text.splitlines():
            try:
                e=json.loads(line)
            except ValueError:
                continue
            if e.get("type")=="turn.completed":
                usage.append({k:v for k,v in e.get("usage",{}).items() if isinstance(v,int)})
        row=dict(task=name,model=MODEL,agent="codex",version=version,reward=score,usage=usage,
                 checksum=r["task_checksum"],output_sha=sha(data) if data is not None else None,
                 log_sha=sha(log.read_bytes()),verifier="separate",started_at=r["started_at"],finished_at=r["finished_at"])
        (out/(name+".json")).write_text(json.dumps(row,indent=2))
        print(name,score,usage)
        done.add(name)
    print("Complete",len(done),"of",len(names))
    assert done==set(names)

{"prepare":prepare,"run":run,"audit":audit}[sys.argv[1]]()

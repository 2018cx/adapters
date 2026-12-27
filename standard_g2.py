"""One standard Harbor OpenCode trial per task; publish only redacted diagnostics."""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys
from braillebench.adapter import PIN, rows, materialize
from braillebench.vision import MODEL

ids = [f"grade-2-{k}" for k in sorted(PIN["images"],key=int)]
shard = int(os.environ["SHARD"])
names=[f"grade-2-{shard}"]
assert names[0] in ids
root=Path("tasks")
out=Path("receipts")
version="1.19.6"
endpoint="https://bedrock-mantle.us-east-1.api.aws/openai/v1"
remote_id="openai."+MODEL

def sha(b):
    return hashlib.sha256(b).hexdigest()

def prepare():
    labels=rows(None)
    root.mkdir()
    for name in names:
        materialize(root,None,name,labels[name],False)
        t=root/name/"task.toml"
        assert t.read_text().count('allowed_hosts = []')==1
        t.write_text(t.read_text().replace('allowed_hosts = []','allowed_hosts = ["bedrock-mantle.us-east-1.api.aws"]'))
        d=root/name/"environment/Dockerfile"
        base=d.read_text()
        assert 'COPY image.png' in base
        d.write_text(f"""FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS builder
RUN python -c "import base64,hashlib,urllib.request; b=urllib.request.urlopen('https://registry.npmjs.org/opencode-linux-x64/-/opencode-linux-x64-{version}.tgz').read(); assert base64.b64encode(hashlib.sha512(b).digest()).decode()=='SUQS023u46+2+wMUej1Cm8VSFpHUd2c6cO4m2r7suRaCgrdIjR1iXr7ebl31xb/gHzaYS65xnj1fxRqHpzhU1A==';open('/oc.tgz','wb').write(b)" && tar xzf /oc.tgz package/bin/opencode
{base.split("COPY image.png")[0]}COPY --from=builder /package/bin/opencode /usr/local/bin/opencode
ENV OPENCODE_DISABLE_AUTOUPDATE=true OPENCODE_DISABLE_MODELS_FETCH=true OPENCODE_DISABLE_DEFAULT_PLUGINS=true
RUN opencode --version
COPY image.png /workspace/image.png
""")
        assert sha((d.parent/"image.png").read_bytes())==PIN["images"][name.split("-")[-1]]
    print("Selected",names)
    subprocess.run(["docker","build","--progress=plain",str(root/names[0]/"environment")],check=True)

def run():
    assert os.environ.get("OPENAI_API_KEY")
    assert os.environ.get("OPENAI_BASE_URL")==endpoint
    assert remote_id=="openai.gpt-5.4-2026-03-05"
    config={"enabled_providers":["openai"],"autoupdate":False,"share":"disabled",
        "agent":{"title":{"disable":True},"summary":{"disable":True}},
        "small_model":"openai/"+MODEL,
        "provider":{"openai":{"options":{"baseURL":endpoint},"models":{MODEL:{"id":remote_id,"name":MODEL,"reasoning":True,"attachment":True,
            "modalities":{"input":["text","image"],"output":["text"]},
            "limit":{"context":272000,"output":128000},
            "options":{"reasoningEffort":"medium","store":False}}}}}}
    args=["harbor","run","-p",str(root.resolve()),"-a","opencode","-m","openai/"+MODEL,
          "--agent-kwarg","version="+version,"--agent-kwarg","reasoning_effort=medium",
          "--agent-kwarg","opencode_config="+json.dumps(config),"--agent-kwarg","disable_web_search=true",
          "-e","docker","-n","2","--job-name","cli","--max-retries","0"]
    import tempfile
    print("Bedrock only",endpoint,remote_id,names)
    with tempfile.TemporaryFile(mode="w+t") as stream:
        p=subprocess.Popen(args,stdout=stream,stderr=subprocess.STDOUT,text=True)
        while p.poll() is None:
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                for log in Path("jobs/cli").glob("*/agent/opencode.txt"):
                    data=log.read_bytes()
                    print("Progress: completed steps",data.count(b'"type":"step_finish"'),"errors",data.count(b'"type":"error"'))
        stream.seek(0)
        messages=stream.read()
    print("CLI exit",p.returncode)
    if p.returncode:
        print("Diagnostics",re.findall(r"(?:[A-Za-z]+Error|[A-Za-z]+Exception|No such option|Invalid value|not supported)",messages)[-10:])

def audit():
    assert not os.environ.get("OPENAI_API_KEY")
    out.mkdir()
    done=set()
    timeouts=set()
    files=0
    for f in sorted(Path("jobs/cli").glob("*/result.json")):
        r=json.loads(f.read_bytes())
        name=r["task_name"].split("/")[-1]
        assert name in names and name not in done
        path=f.parent
        err=r.get("exception_info")
        log=path/"agent/opencode.txt"
        text=log.read_text(errors="replace") if log.exists() else ""
        events=[]
        for line in text.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
        finished=[e["part"] for e in events if e.get("type")=="step_finish"]
        tools=[e["part"].get("tool") for e in events if e.get("type")=="tool_use"]
        if err or not finished or any(e.get("type")=="error" for e in events) or finished[-1].get("reason")!="stop":
            print("Step count",len(finished),"Tools",len(tools),"Events",len(events))

            if err and err.get("exception_type")=="AgentTimeoutError" and finished:
                row=dict(task=name,model=MODEL,agent="opencode",version=version,timeout=True,
                    steps=len(finished),tool_count=len(tools),read_calls=tools.count("read"),
                    log_sha=sha(log.read_bytes()),started_at=r["started_at"],finished_at=r["finished_at"],
                    usage=[{k:v for k,v in s["tokens"].items() if isinstance(v,int)} for s in finished])
                timeouts.add(name)
                (out/(name+".json")).write_text(json.dumps(row,indent=2))
                print("Agent timeout after model steps",name,len(finished))
                continue
            info=str(err)+text[-3000:]
            flags=[k for k in ("encrypted_content","reasoning","invalid_request","instructions","store","stream","tools","text.format","schema","parameter","baseurl","base_url","allowlist","bedrock-mantle","not supported","model_not_found","permission","invalid","unsupported","missing","timeout","denied","subscription","provider","apierror","quota","service_tier","temperature","api key") if k in info.lower()]
            print("Failure flags",flags)
            words=re.findall(r"(?i)\b(?:[a-z]+Error|[a-z]+Exception|[45]\d\d|invalid_request_error|opencode|missing|provider|available|bad|config|value|option|unknown|unrecognized|property|schema|input|expected|connection|invalid_api_key|limit|requires|response|streaming|request|denied|apierror|insufficient_quota|organization|must|verified|verify|billing|encrypted|reasoning|summary|stream|free|credit|inference|supported|unsupported|parameter|invalid|tier|access|requires?|denied|status|model|permission|blocked|enabled|network|dns|proxy|resolve|api|tls|timeout|connect|certificate|failed|not|key|install|file|found|read|write|quota|error|version|opencode|command|auth)\b",info)
            print("Invalid",name,err.get("exception_type") if err else "Missing completed turn",words[-75:])
            continue
        assert r["agent_info"]["name"]=="opencode" and r["verifier_environment_mode"]=="separate"
        score=r["verifier_result"]["rewards"]["reward"]
        assert score in (0,1) and float((path/"verifier/reward.txt").read_text())==score
        ans=path/"artifacts/logs/artifacts/answer.txt"
        data=ans.read_bytes() if ans.is_file() else None
        key=(root/name/"tests/target.txt").read_bytes()
        assert int(data in (key,key+b"\n",key+b"\r\n"))==score
        usage=[{k:v for k,v in step["tokens"].items() if isinstance(v,int)} for step in finished]
        assert sum(v.get("output",0) for v in usage)>0
        row=dict(tool_count=len(tools),read_calls=tools.count("read"),task=name,model=MODEL,provider="bedrock-mantle",remote_id=remote_id,agent="opencode",version=version,reward=score,usage=usage,
                 checksum=r["task_checksum"],output_sha=sha(data) if data is not None else None,
                 log_sha=sha(log.read_bytes()),verifier="separate",started_at=r["started_at"],finished_at=r["finished_at"])
        (out/(name+".json")).write_text(json.dumps(row,indent=2))
        print(name,score,usage)
        files+=int(data is not None)
        done.add(name)
    print("Complete",len(done),"of",len(names))
    assert (done|timeouts)==set(names)

{"prepare":prepare,"run":run,"audit":audit}[sys.argv[1]]()

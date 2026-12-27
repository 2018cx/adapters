"""Ten independent pairs; retain hashes, diagnostics and usage only."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
from braillebench.adapter import materialize, rows, read, PIN
from braillebench.vision import MODEL, transcribe, payload
from ocr_metrics import output_style

shard = int(os.environ["SHARD"])
assert 0 <= shard < 5
indices = range(2*shard+1,2*shard+3)
name = "grade-2-182"
root = Path("tasks")
img = Path("original.png")
out = Path("receipts")
def sha(b):
    return hashlib.sha256(b).hexdigest()

def prepare():
    row=rows(None)[name]
    root.mkdir()
    img.write_bytes(read(None,row["image_path"],PIN["images"]["182"]))
    materialize(root,None,name,row,False)
    assert img.read_bytes()==(root/name/"environment/image.png").read_bytes()
    assert (root/name/"tests/target.txt").read_bytes()==row["ground_truth"].encode()

def run():
    assert os.environ.get("OPENAI_API_KEY")
    for i in indices:
        cmd=["harbor","run","-p",str(root.resolve()),"--agent-import-path","braillebench.agent:BrailleAgent",
             "-m","openai/"+MODEL,"-e","docker","--jobs-dir",str(Path("jobs").resolve()),
             "--job-name",f"p{i}","-n","1","--max-retries","0"]
        with subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
            try:
                transcribe(img.read_bytes(),Path("direct")/str(i))
            except Exception as exc:
                print("Direct error",i,type(exc).__name__,getattr(exc,"code",None))
            print("Harbor",i,proc.wait())

def audit():
    assert not os.environ.get("OPENAI_API_KEY")
    out.mkdir()
    expected=sha(json.dumps(payload(img.read_bytes())).encode())
    truth=(root/name/"tests/target.txt").read_bytes()
    ids=set()
    errors=[]
    for i in indices:
        for side in ("original","harbor"):
            try:
                path=Path("direct")/str(i)
                if side=="harbor":
                    trial,=(Path("jobs")/f"p{i}").glob("*/result.json")
                    result=json.loads(trial.read_bytes())
                    if result.get("exception_info"):
                        print(i,result["exception_info"]["exception_type"])
                    assert result.get("exception_info") is None and result["verifier_environment_mode"]=="separate"
                    path=trial.parent/"agent/vision"
                req=json.loads((path/"request.json").read_bytes())
                r=json.loads((path/"response.json").read_bytes())
                ans=(path/"answer.txt").read_bytes()
                assert req["input_sha256"]==expected and req["image_sha256"]==PIN["images"]["182"]
                assert r["model"]==MODEL and r["status"]=="completed" and not r.get("tools")
                assert r["reasoning"]["effort"]=="medium" and r["id"] not in ids
                raw="".join(c["text"] for t in r["output"] if t["type"]=="message" for c in t["content"] if c["type"]=="output_text")
                assert raw.strip().encode()==ans
                score=int(truth==ans)
                if side=="harbor":
                    assert (trial.parent/"artifacts/logs/artifacts/answer.txt").read_bytes()==ans
                    assert result["verifier_result"]["rewards"]["reward"]==score
                record=dict(task=name,pair=i,side=side,model=MODEL,input_sha=expected,
                    response_id_hash=sha(r["id"].encode()),output_sha=sha(ans),exact=score,
                    chars=len(ans.decode()),style=output_style(ans.decode()),usage=r["usage"],created_at=r["created_at"])
                (out/f"{i}-{side}.json").write_text(json.dumps(record,indent=2))
                ids.add(r["id"])
                print(i,side,record["style"],record["chars"],score)
            except Exception as exc:
                errors.append([i,side,type(exc).__name__,exc.__traceback__.tb_lineno])
    print("Errors:",errors)
    assert not errors and len(ids)==4

{"prepare":prepare,"run":run,"audit":audit}[sys.argv[1]]()

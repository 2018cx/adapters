"""Check pinned upstream proofs. This audit is not a verifier for untrusted submissions."""
import collections
import concurrent.futures
import hashlib
import json
import os
import pathlib
import re
import subprocess
import time
import urllib.request

REV = "2c6532ea2cf929ac1c421532af5951553eaee727"
SHA = "8b4d18614cef03f401425b8a681aaf400127b25c20f1136eeb85af776a1815f4"
URL = f"https://huggingface.co/datasets/RUC-AIBOX/OlymMATH/resolve/{REV}/data/OlymMATH-LEAN.jsonl"
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}


def records():
    raw = urllib.request.urlopen(URL, timeout=60).read()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("dataset digest mismatch")
    rows = [json.loads(x) for x in raw.splitlines() if x.strip()]
    assert [x["unique_id"] for x in rows] == [f"OlymMATH-LEAN-{i}" for i in range(150)]
    return rows


def code(text):
    return re.sub(r"(?s)/-.*?-/|--[^\n]*", "", text)


def info(row):
    def decls(k):
        return re.findall(r"(?m)^\s*(?:private\s+)?axioms?\s+(\S+)", code(row[k]))
    return dict(id=row["unique_id"], subject=row["subject"],
                statement_axioms=decls("formal_statement"), proof_axioms=decls("formal_proof"),
                native=bool(re.search(r"\bnative_decide\b", code(row["formal_proof"]))),
                sha256=hashlib.sha256(row["formal_proof"].encode()).hexdigest())


def scan(row):
    rec = info(row)
    source = pathlib.Path("Proof" + rec["id"].split("-")[-1] + ".lean")
    source.write_text(row["formal_proof"] + "\n#print axioms to_prove\n")
    t0 = time.monotonic()
    try:
        limit = int(os.environ.get("HEARTBEATS", "200000"))
        rec["max_heartbeats"] = limit
        p = subprocess.run(["lean", "-j1", f"-DmaxHeartbeats={limit}", str(source)], timeout=180, capture_output=True, text=True)
        log = p.stdout + p.stderr
        m = re.search(r"'to_prove' depends on axioms:\s*\[([^]]*)\]", log)
        empty = "'to_prove' does not depend on any axioms" in log
        deps = sorted(a.strip() for a in m[1].split(",")) if m else []
        reason = "compile_error" if p.returncode else "missing_report" if not (m or empty) else (
            "declaration" if rec["proof_axioms"] or rec["statement_axioms"] else
            "dependency" if set(deps) - ALLOWED else "candidate")
        rec.update(returncode=p.returncode, dependencies=deps, reason=reason)
        if reason in {"compile_error", "missing_report"}:
            rec["diagnostic"] = log[-2000:]
    except subprocess.TimeoutExpired:
        rec.update(reason="timeout")
    rec["seconds"] = round(time.monotonic() - t0, 2)
    print(rec["id"], rec["reason"], rec["seconds"], flush=True)
    return rec


if __name__ == "__main__":
    rows = records()
    if os.environ.get("RECHECK_IDS"):
        rows = [rows[int(i)] for i in os.environ["RECHECK_IDS"].split(",")]
    if os.environ.get("STATIC_ONLY"):
        results = list(map(info, rows))
        print(collections.Counter((bool(r["proof_axioms"]), bool(r["statement_axioms"]), r["native"]) for r in results))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(scan, rows))
        print(collections.Counter(r["reason"] for r in results))
    pathlib.Path("audit.json").write_text(json.dumps(results, indent=2) + "\n")

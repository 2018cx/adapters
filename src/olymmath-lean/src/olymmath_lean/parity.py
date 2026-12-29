"""Shared whole-proof request and response contract for both parity arms."""

import hashlib
import json
import os
import urllib.request
from pathlib import Path

MODEL = "openai.gpt-5.4-2026-03-05"
ENDPOINT = "https://bedrock-mantle.us-east-1.api.aws/openai/v1/responses"
PARITY_IDS = tuple(
    f"lean-{i}" for i in json.loads(Path(__file__).with_name("split.json").read_bytes())
)
PREFIX = "Return only the complete Lean source. The harness saves your reply as Candidate.lean.\n\n"


def request_bytes(instruction: str) -> bytes:
    payload = {
        "model": MODEL,
        "input": PREFIX + instruction.strip(),
        "reasoning": {"effort": "medium"},
        "max_output_tokens": 32768,
        "tools": [],
        "store": False,
    }
    return json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()


def post(body: bytes) -> dict:
    token = os.environ["AWS_BEARER_TOKEN_BEDROCK"]
    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=1500) as res:
        return json.load(res)


def complete(instruction: str, dest: Path, transport=post) -> Path:
    dest.mkdir(parents=True, exist_ok=False)
    body = request_bytes(instruction)
    (dest / "request.json").write_bytes(body)
    result = transport(body)
    if result.get("status") not in {"completed", "incomplete"} or result.get("error"):
        raise RuntimeError("Incomplete API transaction; no proof scored")
    if result.get("model") not in {MODEL, MODEL.removeprefix("openai.")}:
        raise RuntimeError("Unexpected model snapshot")
    if (
        result["status"] == "incomplete"
        and (result.get("incomplete_details") or {}).get("reason")
        != "max_output_tokens"
    ):
        raise RuntimeError("Unscored response interruption")
    messages = [
        item
        for item in result["output"]
        if item["type"] == "message"
        and item.get("role", "assistant") == "assistant"
        and item.get("phase") in (None, "final_answer")
    ]
    final = next(
        (m for m in reversed(messages) if m.get("phase") == "final_answer"),
        messages[-1] if messages else None,
    )
    parts = final["content"] if final else []
    if not parts and result["status"] == "completed":
        raise RuntimeError("No final message in completed response")
    answer = "".join(p["text"] for p in parts if p["type"] == "output_text").encode()
    path = dest / "Candidate.lean"
    path.write_bytes(answer)
    receipt = {
        "model": result["model"],
        "status": result["status"],
        "usage": result.get("usage"),
        "request_sha256": hashlib.sha256(body).hexdigest(),
        "response_id_sha256": hashlib.sha256(result["id"].encode()).hexdigest(),
        "answer_sha256": hashlib.sha256(answer).hexdigest(),
        "content": parts,
    }
    (dest / "receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return path

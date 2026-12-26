import hashlib
import json


def save_receipt(response, path):
    request = response.request
    message, = request["messages"]
    text, image = message["content"]
    assert message["role"] == "user" and text["type"] == "text"
    assert image["image_url"]["url"].startswith("data:image/png;base64,")
    assert not request.get("tools")
    digest = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    data = dict(request_sha256=digest, model=response.raw.get("model"),
                id=response.raw.get("id"), finish=response.finish_reason,
                usage=response.usage, elapsed=response.elapsed_seconds,
                text=response.text)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    print(path.parent.name, data["model"], data["finish"], flush=True)

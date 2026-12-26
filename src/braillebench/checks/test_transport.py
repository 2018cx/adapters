"""Verify both entry paths offline, without model credentials or network calls."""
import asyncio
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from io import BytesIO

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from braillebench.agent import BrailleAgent
from braillebench.vision import transcribe, PROMPT, MODEL


async def test_one(task, work):
    photo = (task / "environment/image.png").read_bytes()
    requests = []

    def respond(req, timeout):
        requests.append(req.data)
        assert json.loads(req.data)["tools"] == []
        assert json.loads(req.data)["input"][0]["content"][0]["text"] == PROMPT
        return BytesIO(json.dumps({
            "model": MODEL, "status": "completed",
            "output": [{"type": "message", "content": [{"type": "output_text", "text": "Ab C!"}]}]
        }).encode())

    class Environment:
        async def download_file(self, source, dest):
            assert source == "/workspace/image.png"
            Path(dest).write_bytes(photo)

        async def upload_file(self, source, dest):
            assert dest == "/logs/artifacts/answer.txt"
            self.answer = Path(source).read_bytes()

    env = Environment()
    with patch.dict(os.environ, OPENAI_API_KEY="offline-test"), patch("braillebench.vision.urlopen", respond):
        original = transcribe(photo, work / "original")
        agent = BrailleAgent(logs_dir=work / "agent", model_name="openai/" + MODEL)
        await agent.setup(env)
        await agent.run((task / "instruction.md").read_text(), env, None)
    assert len(requests) == 2 and requests[0] == requests[1]
    assert env.answer == original.encode() == b"Ab C!"


async def check():
    tasks = sorted(Path(sys.argv[1]).glob("grade-2-*"))
    assert len(tasks) == 44
    with TemporaryDirectory() as tmp:
        for task in tasks:
            await test_one(task, Path(tmp) / task.name)
    print("44/44 byte-identical request bodies; mocked transport; zero real API calls.")


if __name__ == "__main__":
    asyncio.run(check())

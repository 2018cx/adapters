"""Offline transport assertion. Never contacts an inference service."""
import json
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from braillebench.agent import BrailleAgent
from braillebench.vision import MODEL, PROMPT, payload


class OfflineProbe(BrailleAgent):
    @staticmethod
    def name():
        return "offline-transport-test"

    async def run(self, instruction, environment, context):
        import os
        expected = payload(Path(os.environ["PROBE_PHOTO"]).read_bytes())
        assert not expected["tools"] and len(expected["input"]) == 1
        assert expected["input"][0]["content"][0]["text"] == PROMPT
        assert set(expected)=={"model","store","reasoning","tools","input"}
        assert len(expected["input"][0]["content"]) == 2
        status = await environment.exec("test ! -e /tests/target.txt && test ! -e /solution/oracle.txt && test -f /workspace/image.png")
        assert status.return_code == 0
        def capture(req, timeout):
            assert json.loads(req.data) == expected
            (self.logs_dir/"probe.json").write_text(json.dumps({"input_match":True,"real_api_calls":0}))
            return BytesIO(json.dumps({"model":MODEL,"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"OFFLINE NEGATIVE CONTROL"}]}]}).encode())
        with patch.dict(os.environ,OPENAI_API_KEY="offline"),patch("braillebench.vision.urlopen",capture):
            await super().run(instruction,environment,context)

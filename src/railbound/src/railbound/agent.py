import asyncio
import json
import os
from harbor.agents.base import BaseAgent


class RailboundAgent(BaseAgent):
    @staticmethod
    def name():
        return "railbound"

    def version(self):
        return "0.1.0"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        from models import ModelConfig, create_provider, image_part

        board = self.logs_dir / "board.png"
        await environment.download_file("/app/board.png", board)
        message = {"role": "user", "content": [
            {"type": "text", "text": instruction}, image_part(board)]}
        config = ModelConfig.load(os.environ["RAILBOUND_CONFIG"])
        provider = create_provider(config)
        try:
            response = await asyncio.to_thread(provider.complete, [message])
        finally:
            if hasattr(provider, "close"):
                provider.close()
        from .receipt import save_receipt
        save_receipt(response, self.logs_dir / "receipt.json")
        answer = self.logs_dir / "answer.txt"
        answer.write_bytes(response.text.encode("utf8"))
        (self.logs_dir / "usage.json").write_text(json.dumps({
            "usage": response.usage, "finish": response.finish_reason,
            "elapsed_seconds": response.elapsed_seconds}))
        if response.finish_reason in ("length", "content_filter") or not response.text.strip():
            raise RuntimeError("Incomplete model output")
        await environment.upload_file(answer, "/app/answer.txt")

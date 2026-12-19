FROM python:3.12-slim
WORKDIR /workspace
ENV LITELLM_LOCAL_MODEL_COST_MAP=True MSWEA_SILENT_STARTUP=1 MSWEA_CONFIGURED=true UV_TOOL_DIR=/opt/tools UV_TOOL_BIN_DIR=/usr/local/bin
RUN pip install -q --no-cache-dir uv && uv tool install --no-cache --python /usr/local/bin/python mini-swe-agent==2.4.7 --with 'litellm[mcp]' --with orjson --with fastapi && uv tool list && mini-swe-agent --help

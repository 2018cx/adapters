FROM node:22-bookworm-slim AS cli
RUN npm install -g @openai/codex@0.179.0 && codex --version
FROM python:3.12-slim
WORKDIR /workspace
COPY --from=cli /usr/local/bin/ /usr/local/bin/
COPY --from=cli /usr/local/lib/node_modules/@openai /usr/local/lib/node_modules/@openai
RUN codex --version

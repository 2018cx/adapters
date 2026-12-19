FROM node:22-bookworm-slim AS cli
RUN npm install -g opencode-ai@1.19.6 && opencode --version
FROM python:3.12-slim
WORKDIR /workspace
COPY --from=cli /usr/local/bin/ /usr/local/bin/
COPY --from=cli /usr/local/lib/node_modules/opencode-ai /usr/local/lib/node_modules/opencode-ai
ENV OPENCODE_DISABLE_AUTOUPDATE=true OPENCODE_DISABLE_MODELS_FETCH=true
RUN opencode --version

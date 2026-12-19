FROM node:22-bookworm-slim AS cli
RUN npm install --prefix /deps --ignore-scripts --no-audit --no-fund opencode-linux-x64@1.19.6 \
    && cp /deps/node_modules/opencode-linux-x64/bin/opencode* /tmp/opencode \
    && chmod 755 /tmp/opencode
FROM python:3.12-slim
WORKDIR /workspace
COPY --from=cli /tmp/opencode /usr/local/bin/opencode
ENV OPENCODE_DISABLE_AUTOUPDATE=true OPENCODE_DISABLE_MODELS_FETCH=true
RUN test "$(opencode --version)" = "1.19.6"

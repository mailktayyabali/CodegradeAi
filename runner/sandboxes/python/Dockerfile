FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/workspace

RUN groupadd --gid 10001 sandbox \
    && useradd --uid 10001 --gid sandbox --home-dir /workspace --shell /usr/sbin/nologin --no-create-home sandbox \
    && mkdir -p /workspace /opt/sandbox \
    && chown 10001:10001 /workspace

COPY run.sh /opt/sandbox/run.sh
RUN sed -i 's/\r$//' /opt/sandbox/run.sh && chmod 0555 /opt/sandbox/run.sh && chown root:root /opt/sandbox/run.sh

WORKDIR /workspace
USER 10001:10001

ENTRYPOINT ["/opt/sandbox/run.sh"]

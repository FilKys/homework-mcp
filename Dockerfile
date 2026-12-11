FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir pytest ruff

WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY skeleton /opt/speckit-skeleton
COPY samples /opt/speckit-demo
COPY entrypoint.sh /entrypoint.sh
RUN python -m pip install --no-cache-dir . \
    && chmod +x /entrypoint.sh

ENV WORK_ROOT=/work
ENV SPECKIT_SKELETON=/opt/speckit-skeleton
EXPOSE 8080

ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "-m", "specserver"]

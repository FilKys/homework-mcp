FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir pytest ruff

WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY skeleton /opt/speckit-skeleton
RUN python -m pip install --no-cache-dir .

ENV WORK_ROOT=/work
ENV SPECKIT_SKELETON=/opt/speckit-skeleton
EXPOSE 8080

CMD ["python", "-m", "specserver"]

# syntax=docker/dockerfile:1

ARG MANGAL_SHA=725d0723cff51138fb52e060f3418e49cae8fd6f
ARG KCC_SHA=d2288fb5dbd85d39b5a36fc2ac465c69ba14a7aa

# STAGE 1: mangal (Go). Same ldflags as the mangal Makefile.
FROM golang:1.19 AS mangal
ARG MANGAL_SHA
RUN test -n "$MANGAL_SHA" && \
    git clone https://github.com/daniloaleixo/mangal /src && \
    git -C /src checkout "$MANGAL_SHA"
WORKDIR /src
RUN CGO_ENABLED=0 go build -o /out/mangal -ldflags="\
-X 'github.com/metafates/mangal/constant.BuiltAt=$(date -u)' \
-X 'github.com/metafates/mangal/constant.BuiltBy=docker' \
-X 'github.com/metafates/mangal/constant.Revision=$(git rev-parse --short HEAD)' \
-s -w"

# STAGE 2: KCC source, pinned
FROM golang:1.19 AS kcc-src
ARG KCC_SHA
RUN test -n "$KCC_SHA" && \
    git clone https://github.com/daniloaleixo/kcc /opt/kcc && \
    git -C /opt/kcc checkout "$KCC_SHA" && \
    rm -rf /opt/kcc/.git

# STAGE 3: Python builder (pattern from KCC's own Dockerfile)
FROM python:3.13-slim-bookworm AS builder
RUN DEBIAN_FRONTEND=noninteractive apt-get update -y && \
    apt-get install -y --no-install-recommends \
      build-essential cmake libffi-dev libfreetype6-dev libfontconfig1-dev \
      libpng-dev libjpeg-dev libssl-dev libxft-dev make python3-dev
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir --upgrade pip
RUN /opt/venv/bin/pip install --no-cache-dir numpy==2.3.4
RUN /opt/venv/bin/pip install --no-cache-dir PyMuPDF==1.26.6
COPY --from=kcc-src /opt/kcc/requirements-docker.txt /tmp/requirements-docker.txt
RUN /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements-docker.txt
COPY pyproject.toml /src/pyproject.toml
COPY kindlemanga /src/kindlemanga
RUN /opt/venv/bin/pip install --no-cache-dir /src

# STAGE 4: final
FROM python:3.13-slim-bookworm
RUN DEBIAN_FRONTEND=noninteractive apt-get update -y && \
    apt-get install -y --no-install-recommends p7zip-full libgl1 && \
    rm -rf /var/lib/apt/lists/*
COPY --from=builder /opt/venv /opt/venv
COPY --from=kcc-src /opt/kcc /opt/kcc
COPY --from=mangal /out/mangal /usr/local/bin/mangal
# kindlegen is not shipped; the launcher mounts it at /opt/kcc/kindlegen
RUN ln -s /opt/kcc/kindlegen/kindlegen /usr/local/bin/kindlegen
ENV PATH="/opt/venv/bin:$PATH" \
    KINDLEMANGA_KCC_DIR=/opt/kcc \
    PYTHONUNBUFFERED=1
WORKDIR /work
ENTRYPOINT ["kindlemanga"]

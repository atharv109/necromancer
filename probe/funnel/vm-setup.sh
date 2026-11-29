#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
docker info >/dev/null
mkdir -p "${NECRO_CACHE:-$HOME/necro-cache}"
~/.local/bin/uv sync
~/.local/bin/uv run --no-sync python -c "from engine import sandbox; sandbox.ensure_base_image(); sandbox._build_image_if_missing('necro-era:3.8', 'FROM python:3.8-slim\nRUN pip install --no-cache-dir uv\n')"
docker pull python:3.13-slim
echo "VM setup complete; funnel Docker images are ready."

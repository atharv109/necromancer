"""Provisioning of the Record image (image setup only).

The Record stage needs a ``python:3.8-slim`` with ``uv`` available (for
``--exclude-newer`` resolution). ``ensure_record_image`` builds it once if
missing, mirroring ``sandbox.ensure_base_image``: probe with
``docker image inspect`` and, on absence, ``docker build`` a two-line Dockerfile.
The Replay stage reuses the engine's existing ``python:3.13-slim`` image, so no
new 3.13 image is built here. This module is not a migration rule and defines no
RULE_ID.
"""
from __future__ import annotations

from engine.sandbox import _build_image_if_missing

RECORD_IMAGE = "necro-uv38:3.8"


def ensure_record_image() -> None:
    """Build the uv-capable python:3.8-slim Record image once if missing.

    Mirrors ``sandbox.ensure_base_image``: a probe with ``docker image inspect``
    followed, on absence, by a ``docker build`` of a two-line Dockerfile
    (``FROM python:3.8-slim`` + ``RUN pip install --no-cache-dir uv``) through
    the shared ``_build_image_if_missing`` helper.
    """
    base_line = "FROM python:3.8-slim"
    pip_line = "RUN pip install --no-cache-dir uv"
    _build_image_if_missing(RECORD_IMAGE, base_line + " \n" + pip_line)

"""JSONL logging. Never logs secrets."""
from __future__ import annotations

import json
import logging
import os
from datetime import date


def setup_logging(log_dir: str = "logs") -> logging.Logger:
    os.makedirs(log_dir, exist_ok=True)
    logger = logging.getLogger("wsdm-cup")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(console)
    # Plain-text console log; structured events go to the JSONL file
    # via log_event() so the file stays machine-readable.
    return logger


def log_event(log_dir: str, event: dict) -> None:
    """Append one JSON event (no secrets — callers must not pass keys)."""
    os.makedirs(log_dir, exist_ok=True)
    path = os.path.join(log_dir, f"run-{date.today().isoformat()}.jsonl")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")

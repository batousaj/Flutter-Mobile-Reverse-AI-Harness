"""harness.local.json: settings for this machine (provider, SDK folders, cleanup, UI projects)."""

from __future__ import annotations

import json
from typing import Callable

from harness.paths import LOCAL_CONFIG


def load() -> dict:
    try:
        return json.loads(LOCAL_CONFIG.read_text()) if LOCAL_CONFIG.is_file() else {}
    except ValueError:
        return {}


def update(change: Callable[[dict], None]) -> dict:
    """Reads the file, lets `change` edit the dict in place, writes it back."""
    cfg = load()
    change(cfg)
    LOCAL_CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + '\n')
    return cfg

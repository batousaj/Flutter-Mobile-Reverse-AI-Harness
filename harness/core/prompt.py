"""Builds an agent's prompt: task template, project profile, input documents."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def render(template: str, values: Dict[str, str]) -> str:
    for key, value in values.items():
        template = template.replace('{{' + key + '}}', value)
    return template


def load_profile(path: Optional[str]) -> dict:
    if not path:
        return {}
    return json.loads(Path(path).read_text())


def read_input(path: Optional[str]) -> Tuple[str, List[Path], Optional[Path]]:
    """--input is a file (requirement doc, log) or a previous run folder.

    Returns the text for the prompt, folders the agent may read, and, for a
    run folder, the workspace that run used.
    """
    if not path:
        return '(none)', [], None
    p = Path(path).resolve()
    if p.is_dir():
        ws = None
        if (p / 'meta.json').exists():
            ws_path = Path(json.loads((p / 'meta.json').read_text()).get('workspace', ''))
            ws = ws_path if ws_path.is_dir() else None
        # A previous run: hand over its answer, prompt and contract so the
        # output guard can judge it against what was actually asked.
        parts = []
        for name in ('meta.json', 'prompt.md', 'output.json', 'questions.jsonl'):
            f = p / name
            if f.exists():
                parts.append(f'### {name}\n```\n{f.read_text()}\n```')
        return '\n\n'.join(parts) or f'(empty run folder {p})', [p], ws
    return f'### {p.name}\n```\n{p.read_text()}\n```', [p.parent], None


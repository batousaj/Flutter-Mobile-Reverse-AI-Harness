"""Output contract enforced by the harness itself, for any AI agent.

Claude Code validates against --json-schema on its own; most other agent CLIs
just print text. So the harness pulls the JSON object out of the answer and
validates it here (a small subset of JSON Schema: type, properties, required,
enum, items, additionalProperties), with no third-party packages.
"""

from __future__ import annotations

import json
import re
from typing import Any, List, Optional

_TYPES = {
    'object': dict, 'array': list, 'string': str, 'boolean': bool, 'null': type(None),
    'integer': int, 'number': (int, float),
}


def _is(value: Any, t: str) -> bool:
    if t in ('integer', 'number') and isinstance(value, bool):
        return False
    return isinstance(value, _TYPES.get(t, object))


def validate(value: Any, schema: dict, path: str = '$') -> List[str]:
    errors: List[str] = []
    if 'enum' in schema and value not in schema['enum']:
        errors.append(f'{path}: {value!r} is not one of {schema["enum"]}')
        return errors
    t = schema.get('type')
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(_is(value, x) for x in types):
            errors.append(f'{path}: expected {"/".join(types)}, got {type(value).__name__}')
            return errors
    if isinstance(value, dict):
        props = schema.get('properties', {})
        for key in schema.get('required', []):
            if key not in value:
                errors.append(f'{path}: missing required field "{key}"')
        for key, sub in value.items():
            if key in props:
                errors += validate(sub, props[key], f'{path}.{key}')
            elif isinstance(schema.get('additionalProperties'), dict):
                errors += validate(sub, schema['additionalProperties'], f'{path}.{key}')
    if isinstance(value, list) and isinstance(schema.get('items'), dict):
        for i, item in enumerate(value):
            errors += validate(item, schema['items'], f'{path}[{i}]')
    return errors


def extract_json(text: str) -> Optional[Any]:
    """Finds the answer's JSON object: the whole text, a ```json fence, or the last balanced {...}."""
    if not text:
        return None
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for block in reversed(re.findall(r'```(?:json)?\s*\n(.*?)```', text, re.S)):
        try:
            return json.loads(block)
        except json.JSONDecodeError:
            continue
    # Last top-level {...} in the text.
    depth, start, last = 0, None, None
    in_str = esc = False
    for i, ch in enumerate(text):
        if in_str:
            esc = (ch == '\\') and not esc
            if ch == '"' and not esc:
                in_str = False
            continue
        if ch == '"':
            in_str, esc = True, False
        elif ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}' and depth:
            depth -= 1
            if depth == 0 and start is not None:
                last = (start, i + 1)
    if last:
        try:
            return json.loads(text[last[0]:last[1]])
        except json.JSONDecodeError:
            return None
    return None


def example(schema: dict) -> Any:
    """A minimal value that satisfies the schema (used by the mock provider)."""
    if 'enum' in schema:
        return schema['enum'][0]
    t = schema.get('type')
    t = t[0] if isinstance(t, list) else t
    if t == 'object' or 'properties' in schema:
        return {k: example(v) for k, v in schema.get('properties', {}).items() if k in schema.get('required', [])}
    if t == 'array':
        return [example(schema['items'])] if isinstance(schema.get('items'), dict) else []
    return {'string': 'mock', 'integer': 0, 'number': 0, 'boolean': True, 'null': None}.get(t, 'mock')

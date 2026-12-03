"""Any agent CLI, described by JSON. No Python needed to add one.

Config keys (all optional except "command"); every "args" list may use the
placeholders listed in PLACEHOLDERS:

  "command":       ["codex", "exec"]              base command
  "binary":        "codex"                        what `setup` looks for on PATH
  "prompt":        {"via": "arg"|"stdin"|"file", "args": ["-p", "{prompt}"]}
  "system_prompt": {"via": "prepend"} | {"via": "args", "args": ["--append-system-prompt", "{system}"]}
                   | {"via": "file", "args": ["--system-prompt-file", "{system_file}"]}
  "model":         {"args": ["--model", "{model}"], "map": {"sonnet": "gpt-5", "opus": null}}
                   (null or missing mapping -> flag omitted, the CLI's default model is used)
  "schema":        {"args": ["--output-schema", "{schema_file}"]}     the CLI validates JSON itself
  "permissions":   {"read_only": [...], "write": [...],               sandbox flags per agent kind
                    "allowed_tools_args": ["--allowedTools", "{allowed_tools}"],
                    "disallowed_tools_args": [...]}                    native allow-lists
  "budget":        {"args": ["--max-budget-usd", "{budget}"]}
  "max_turns":     {"args": ["--max-turns", "{max_turns}"]}
  "add_dir":       {"args": ["--add-dir", "{dir}"]}                    repeated per extra folder
  "session":       {"new_args": ["--session-id", "{session_id}"],      name a new session
                    "resume_args": ["--resume", "{resume_id}"],        or "resume_command": [...]
                    "id_path": "session_id"}                           where the id is in the JSON output
  "output":        {"format": "text"|"json"|"jsonl", "args": [...], "from_file": "{last_message_file}",
                    "text_path": "result", "structured_path": null, "cost_path": "total_cost_usd",
                    "turns_path": "num_turns", "error_path": "is_error"}
  "env":           {"MY_KEY": "${MY_KEY}"}
  "extra_args":    [...]                                               always appended
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional

from harness.providers.claude_cli import AgentResult
from harness.providers.base import Provider, Request

PLACEHOLDERS = ('{prompt}', '{prompt_file}', '{system}', '{system_file}', '{model}', '{schema_file}',
                '{allowed_tools}', '{disallowed_tools}', '{budget}', '{max_turns}', '{dir}',
                '{session_id}', '{resume_id}', '{last_message_file}', '{run_dir}', '{cwd}')


def _get(data: Any, path: Optional[str]) -> Any:
    if not path:
        return None
    for part in path.split('.'):
        if isinstance(data, dict):
            data = data.get(part)
        elif isinstance(data, list) and part.lstrip('-').isdigit():
            idx = int(part)
            data = data[idx] if -len(data) <= idx < len(data) else None
        else:
            return None
    return data


def _expand_env(value: str) -> str:
    return re.sub(r'\$\{(\w+)\}', lambda m: os.environ.get(m.group(1), ''), value)


class CliProvider(Provider):
    kind = 'cli'

    # ------------------------------------------------------------ capabilities
    def capabilities(self) -> Dict[str, bool]:
        c = self.cfg
        perms = c.get('permissions') or {}
        sess = c.get('session') or {}
        return {
            'skills': False,                       # skills are inlined into the prompt
            'schema': bool(c.get('schema')),
            # Only an allow-list or a read-only sandbox restricts; a "write" flag like --yolo allows everything.
            'permissions': bool(perms.get('allowed_tools_args') or perms.get('read_only')),
            'budget': bool(c.get('budget')),
            'sessions': bool((sess.get('resume_args') or sess.get('resume_command')) and
                             (sess.get('new_args') or sess.get('id_path'))),
        }

    def available(self) -> bool:
        binary = self.cfg.get('binary') or (self.cfg.get('command') or [''])[0]
        return bool(binary) and shutil.which(binary) is not None

    # ------------------------------------------------------------ prompt
    def _system_text(self, req: Request) -> str:
        """Role + skills + allowed actions: what Claude Code gets from flags, as text."""
        parts = [req.spec.role_file.read_text()]
        skills = []
        for name in req.spec.skills:
            f = req.spec.dir / 'skills' / name / 'SKILL.md'
            if f.is_file():
                body = re.sub(r'^---\n.*?\n---\n', '', f.read_text(), count=1, flags=re.S)
                skills.append(f'### Skill: {name}\n{body.strip()}')
        if skills:
            parts.append('## Your skills\nThese are your skills, already loaded. Where the task says to '
                         '"invoke your skill", follow the matching section below.\n\n' + '\n\n'.join(skills))
        tools = [t for t in req.allowed_tools if t != 'Skill']
        cmds = [t[5:-1] for t in tools if t.startswith('Bash(')]
        plain = [t for t in tools if not t.startswith('Bash(')]
        rules = ['## Allowed actions', f'Tools: {", ".join(plain) or "none"}.']
        rules.append('Shell commands: only ' + ', '.join(f'`{c}`' for c in cmds) + '.' if cmds
                     else 'Shell commands: none. Do not run any command.')
        if not any(t in ('Edit', 'Write') for t in tools):
            rules.append('You must not create, edit or delete any file.')
        if req.disallowed_tools:
            rules.append('Never: ' + ', '.join(f'`{t}`' for t in req.disallowed_tools) + '.')
        rules.append('Finish with ONLY the JSON object required by the output schema below (no prose after it).')
        rules.append('## Output schema\n```json\n' + req.schema + '\n```')
        parts.append('\n'.join(rules))
        return '\n\n'.join(parts)

    # ------------------------------------------------------------ command
    def _values(self, req: Request) -> Dict[str, str]:
        model_cfg = self.cfg.get('model') or {}
        wanted = req.model or req.spec.model
        mapping = model_cfg.get('map')
        model = (mapping.get(wanted) if isinstance(mapping, dict) else wanted) or ''
        prefix = req.log_prefix
        files = {
            'prompt_file': req.run_dir / f'{prefix}provider-prompt.md',
            'system_file': req.run_dir / f'{prefix}provider-system.md',
            'schema_file': req.run_dir / f'{prefix}provider-schema.json',
            'last_message_file': req.run_dir / f'{prefix}last-message.txt',
        }
        return {
            'model': model, 'allowed_tools': ','.join(req.allowed_tools),
            'disallowed_tools': ','.join(req.disallowed_tools),
            'budget': '' if req.budget is None else str(req.budget),
            'max_turns': str(req.max_turns or req.spec.max_turns),
            'session_id': req.session_id or '', 'resume_id': req.resume or '',
            'run_dir': str(req.run_dir), 'cwd': str(req.cwd),
            **{k: str(v) for k, v in files.items()},
        }

    def _full_prompt(self, req: Request) -> str:
        if req.resume:
            return req.prompt   # resumed session already holds the role and skills
        sys_cfg = self.cfg.get('system_prompt') or {'via': 'prepend'}
        if sys_cfg.get('via', 'prepend') == 'prepend':
            return self._system_text(req) + '\n\n---\n\n' + req.prompt
        return req.prompt

    @staticmethod
    def _fill(args: List[str], values: Dict[str, str]) -> List[str]:
        out = []
        for a in args or []:
            for k, v in values.items():
                a = a.replace('{' + k + '}', v)
            out.append(a)
        return out

    def command(self, req: Request) -> List[str]:
        c = self.cfg
        v = self._values(req)
        prompt = self._full_prompt(req)
        v['prompt'] = prompt
        v['system'] = self._system_text(req)
        sess = c.get('session') or {}
        if req.resume and sess.get('resume_command'):
            cmd = self._fill(sess['resume_command'], v)
        else:
            cmd = list(c['command'])
            if req.resume:
                cmd += self._fill(sess.get('resume_args'), v)
            elif req.session_id and sess.get('new_args'):
                cmd += self._fill(sess['new_args'], v)
        sys_cfg = c.get('system_prompt') or {'via': 'prepend'}
        if sys_cfg.get('via') in ('args', 'file') and not req.resume:
            cmd += self._fill(sys_cfg.get('args'), v)
        if v['model'] and c.get('model'):
            cmd += self._fill(c['model'].get('args'), v)
        if c.get('schema'):
            cmd += self._fill(c['schema'].get('args'), v)
        perms = c.get('permissions') or {}
        cmd += self._fill(perms.get('write' if req.writes else 'read_only'), v)
        if perms.get('allowed_tools_args') and req.allowed_tools:
            cmd += self._fill(perms['allowed_tools_args'], v)
        if perms.get('disallowed_tools_args') and req.disallowed_tools:
            cmd += self._fill(perms['disallowed_tools_args'], v)
        if c.get('budget') and req.budget is not None:
            cmd += self._fill(c['budget'].get('args'), v)
        if c.get('max_turns'):
            cmd += self._fill(c['max_turns'].get('args'), v)
        for d in req.add_dirs:
            cmd += self._fill((c.get('add_dir') or {}).get('args'), {**v, 'dir': str(d)})
        cmd += self._fill((c.get('output') or {}).get('args'), v)
        cmd += self._fill(c.get('extra_args'), v)
        pcfg = c.get('prompt') or {'via': 'arg', 'args': ['{prompt}']}
        if pcfg.get('via', 'arg') in ('arg', 'file'):
            cmd += self._fill(pcfg.get('args') or (['{prompt}'] if pcfg.get('via', 'arg') == 'arg'
                                                     else ['{prompt_file}']), v)
        return cmd

    # ------------------------------------------------------------ run
    def run(self, req: Request) -> AgentResult:
        c = self.cfg
        v = self._values(req)
        prompt = self._full_prompt(req)
        Path = type(req.run_dir)
        Path(v['prompt_file']).write_text(prompt)
        Path(v['system_file']).write_text(self._system_text(req))
        Path(v['schema_file']).write_text(req.schema)
        cmd = self.command(req)
        pcfg = c.get('prompt') or {'via': 'arg'}
        stdin = prompt if pcfg.get('via') == 'stdin' else None
        env = {**os.environ, **{k: _expand_env(str(x)) for k, x in (c.get('env') or {}).items()}, **req.env}
        started = time.monotonic()
        try:
            proc = subprocess.run(cmd, cwd=req.cwd, input=stdin, capture_output=True, text=True,
                                  timeout=req.timeout, env=env)
        except FileNotFoundError:
            return AgentResult(False, None, '', 0.0, 0, 0.0, [], f'"{cmd[0]}" is not installed or not on PATH', {})
        except subprocess.TimeoutExpired:
            return AgentResult(False, None, '', 0.0, 0, time.monotonic() - started, [],
                               f'timeout after {req.timeout}s', {})
        duration = time.monotonic() - started
        (req.run_dir / f'{req.log_prefix}stdout.json').write_text(proc.stdout)
        (req.run_dir / f'{req.log_prefix}stderr.txt').write_text(proc.stderr)
        return self._parse(proc, v, duration)

    def _parse(self, proc, v: Dict[str, str], duration: float) -> AgentResult:
        out_cfg = self.cfg.get('output') or {'format': 'text'}
        fmt = out_cfg.get('format', 'text')
        raw: Dict[str, Any] = {}
        if fmt == 'json':
            try:
                raw = json.loads(proc.stdout)
            except json.JSONDecodeError:
                raw = {}
        elif fmt == 'jsonl':
            events = []
            for line in proc.stdout.splitlines():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
            raw = {'events': events, **(events[-1] if events and isinstance(events[-1], dict) else {})}

        text = ''
        if out_cfg.get('from_file'):
            f = self._fill([out_cfg['from_file']], v)[0]
            text = open(f).read() if os.path.isfile(f) else ''
        if not text:
            text = _get(raw, out_cfg.get('text_path')) if raw and out_cfg.get('text_path') else ''
            if not isinstance(text, str):
                text = json.dumps(text) if text is not None else ''
        if not text and fmt == 'text':
            text = proc.stdout
        structured = _get(raw, out_cfg.get('structured_path'))
        cost = _get(raw, out_cfg.get('cost_path'))
        turns = _get(raw, out_cfg.get('turns_path'))
        err_flag = _get(raw, out_cfg.get('error_path'))
        session = _get(raw, (self.cfg.get('session') or {}).get('id_path')) or v.get('session_id') or None
        raw['_session_id'] = session

        error = None
        if proc.returncode != 0 or err_flag:
            error = f'{self.name} exited {proc.returncode}: ' + (proc.stderr or proc.stdout)[-500:].strip()
        return AgentResult(
            ok=error is None, structured=structured if isinstance(structured, dict) else None, text=text,
            cost_usd=float(cost) if isinstance(cost, (int, float)) else 0.0,
            turns=int(turns) if isinstance(turns, int) else 0, duration_sec=duration,
            permission_denials=_get(raw, out_cfg.get('denials_path')) or [], error=error, raw=raw)

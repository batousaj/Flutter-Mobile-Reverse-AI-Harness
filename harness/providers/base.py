"""Provider interface and the provider-independent run loop."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, List, Optional

from harness.core import schema as schema_mod
from harness.core.agents import AgentSpec
from harness.providers.claude_cli import AgentResult

# What a provider can enforce itself. Anything it can't, the harness covers as
# far as it can, and the report says so.
CAPABILITIES = {
    'skills': 'loads each agent\'s skills natively (else: skill text is inlined into the prompt)',
    'schema': 'validates the JSON answer itself (else: the harness extracts and validates it, one retry)',
    'permissions': 'refuses tools outside the allow-list while running (else: clone + post-run git check)',
    'budget': 'stops at a cost limit (else: only the timeout limits a run)',
    'sessions': 'saves sessions that `ask` can resume (else: `ask` replays the run\'s output as context)',
}


@dataclass
class Request:
    spec: AgentSpec
    prompt: str
    cwd: Path
    run_dir: Path
    schema: str                      # JSON schema text
    allowed_tools: List[str]
    disallowed_tools: List[str]
    model: Optional[str] = None
    budget: Optional[float] = None
    max_turns: Optional[int] = None
    add_dirs: List[Path] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    timeout: int = 1800
    session_id: Optional[str] = None   # new session to create (if the provider can name it)
    resume: Optional[str] = None       # session to resume (fork) for `ask`
    log_prefix: str = ''

    @property
    def writes(self) -> bool:
        """True when the agent may change files or run commands (vs. read-only)."""
        # The harness's own `run.py ask` command doesn't make an agent a writer.
        return any(t in ('Edit', 'Write') or (t.startswith('Bash') and ' ask *' not in t)
                   for t in self.allowed_tools)


class Provider:
    kind = 'base'

    def __init__(self, name: str, cfg: dict):
        self.name = name
        self.cfg = cfg

    @property
    def label(self) -> str:
        return self.cfg.get('label', self.name)

    @property
    def verified(self) -> bool:
        return bool(self.cfg.get('verified', False))

    def capabilities(self) -> Dict[str, bool]:
        raise NotImplementedError

    def command(self, req: Request) -> List[str]:
        """The command line (for command.sh and dry runs)."""
        raise NotImplementedError

    def run(self, req: Request) -> AgentResult:
        raise NotImplementedError

    def available(self) -> bool:
        return True

    def fix_request(self, req: Request, result: AgentResult, errors: List[str]) -> Request:
        """A follow-up asking the agent to repair an invalid answer."""
        msg = ('Your previous answer did not match the required JSON schema:\n- ' + '\n- '.join(errors[:15]) +
               '\n\nReply with ONLY the corrected JSON object, no prose, no code fences.')
        if self.capabilities().get('sessions') and result.raw.get('_session_id'):
            return replace(req, prompt=msg, resume=result.raw['_session_id'], session_id=None,
                           log_prefix=req.log_prefix + 'fix-')
        return replace(req, prompt=req.prompt + '\n\n## Your previous answer\n' + (result.text or '')[-6000:] +
                       '\n\n' + msg, log_prefix=req.log_prefix + 'fix-')


def execute(provider: Provider, req: Request) -> AgentResult:
    """Runs a request and makes sure the answer is schema-valid JSON, whatever the provider."""
    result = provider.run(req)
    schema = json.loads(req.schema)
    if result.error and result.structured is None and not result.text:
        return result
    structured = result.structured if result.structured is not None else schema_mod.extract_json(result.text)
    errors = schema_mod.validate(structured, schema) if structured is not None else ['no JSON object in the answer']
    if errors:
        retry = provider.run(provider.fix_request(req, result, errors))
        fixed = retry.structured if retry.structured is not None else schema_mod.extract_json(retry.text)
        fixed_errors = schema_mod.validate(fixed, schema) if fixed is not None else ['no JSON object in the answer']
        result.cost_usd += retry.cost_usd
        result.turns += retry.turns
        result.duration_sec += retry.duration_sec
        if not fixed_errors:
            structured, errors = fixed, []
        else:
            errors = fixed_errors
    result.structured = structured if not errors else None
    if errors and not result.error:
        result.error = 'answer does not match the output schema: ' + '; '.join(errors[:5])
    result.ok = result.error is None
    return result

"""Claude Code: the reference provider, every harness guarantee is a native flag."""

from __future__ import annotations

import shutil
from typing import Dict, List

from harness.providers import claude_cli
from harness.providers.base import Provider, Request


class ClaudeCodeProvider(Provider):
    kind = 'claude-code'

    def capabilities(self) -> Dict[str, bool]:
        return {'skills': True, 'schema': True, 'permissions': True, 'budget': True, 'sessions': True}

    def available(self) -> bool:
        return shutil.which(self.cfg.get('binary', 'claude')) is not None

    def command(self, req: Request) -> List[str]:
        cmd = claude_cli.build_command(
            req.spec, req.prompt, req.model, req.budget, req.add_dirs, session_id=req.session_id,
            resume=req.resume, allowed_tools=req.allowed_tools, schema=req.schema, max_turns=req.max_turns)
        cmd[0] = self.cfg.get('binary', 'claude')
        return cmd

    def run(self, req: Request):
        result = claude_cli.run(self.command(req), req.cwd, req.timeout, req.run_dir,
                                env=req.env, log_prefix=req.log_prefix)
        result.raw['_session_id'] = result.raw.get('session_id') or req.session_id
        return result

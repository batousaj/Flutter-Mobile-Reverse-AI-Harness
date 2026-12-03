"""Loads agent definitions from agents/<id>/.

An agent folder is two things at once:
  * a Claude Code plugin (.claude-plugin/plugin.json + skills/), which the
    harness loads with --plugin-dir so the agent gets exactly its own skills;
  * a harness role (agent.json, role.md, task.md, output.schema.json), which
    sets the model, tools, limits, prompt and the shape of the answer.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from harness.paths import AGENTS_DIR


@dataclass
class AgentSpec:
    id: str
    name: str
    description: str
    model: str
    max_turns: int
    max_budget_usd: float
    timeout_sec: int
    workspace: str  # 'copy' (isolated clone) or 'in-place' (read-only agents)
    allowed_tools: List[str]
    disallowed_tools: List[str]
    skills: List[str]
    default_task: str
    effort: Optional[str] = None
    # Peers this agent may question while it runs: {"can_ask": [...], "max_questions": n, "answer_budget_usd": x}
    ask: Optional[dict] = None
    provider: Optional[str] = None   # pin this agent to one AI agent, e.g. a different model for the guard
    dir: Path = field(default_factory=Path)

    @property
    def plugin_name(self) -> str:
        data = json.loads((self.dir / '.claude-plugin' / 'plugin.json').read_text())
        return data['name']

    @property
    def role_file(self) -> Path:
        return self.dir / 'role.md'

    @property
    def task_template(self) -> str:
        return (self.dir / 'task.md').read_text()

    @property
    def schema_file(self) -> Path:
        return self.dir / 'output.schema.json'

    def qualified_skills(self) -> List[str]:
        # Plugin skills are namespaced as <plugin>:<skill> inside Claude Code.
        return [f'{self.plugin_name}:{s}' for s in self.skills]


def list_agents() -> List[AgentSpec]:
    return [load_agent(p.name) for p in sorted(AGENTS_DIR.iterdir()) if (p / 'agent.json').is_file()]


def resolve_agent_id(query: str) -> str:
    """Accepts '01-flutter', '01', 'flutter' or 'unit' and returns the folder name."""
    names = sorted(p.name for p in AGENTS_DIR.iterdir() if (p / 'agent.json').is_file())
    if query in names:
        return query
    matches = [n for n in names if n.startswith(query) or query in n]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f'No agent matches "{query}". Available: {", ".join(names)}')
    raise SystemExit(f'"{query}" is ambiguous: {", ".join(matches)}')


def load_agent(agent_id: str) -> AgentSpec:
    folder = AGENTS_DIR / resolve_agent_id(agent_id)
    raw = json.loads((folder / 'agent.json').read_text())
    return AgentSpec(
        id=raw['id'],
        name=raw['name'],
        description=raw['description'],
        model=raw.get('model', 'sonnet'),
        max_turns=int(raw.get('max_turns', 30)),
        max_budget_usd=float(raw.get('max_budget_usd', 1.0)),
        timeout_sec=int(raw.get('timeout_sec', 1800)),
        workspace=raw.get('workspace', 'copy'),
        allowed_tools=list(raw.get('allowed_tools', [])),
        disallowed_tools=list(raw.get('disallowed_tools', [])),
        skills=list(raw.get('skills', [])),
        default_task=raw.get('default_task', ''),
        effort=raw.get('effort'),
        ask=raw.get('ask'),
        provider=raw.get('provider'),
        dir=folder,
    )

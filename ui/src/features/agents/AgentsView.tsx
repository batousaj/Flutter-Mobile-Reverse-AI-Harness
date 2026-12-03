import { useHarness } from '../../app/HarnessContext';
import { ViewHead } from '../../components/Shell';
import { num } from '../../lib/agents';
import { money } from '../../lib/format';

export function AgentsView() {
  const { state } = useHarness();
  return (
    <>
      <ViewHead title="Agents" note="agents/<id>/ (agent.json, role.md, skills/)" />
      <div className="cards">
        {state?.agents.map((a) => (
          <div key={a.id} className="card">
            <div className="an-num">{num(a.id)}</div>
            <h3>{a.name}</h3>
            <div className="muted small">{a.description}</div>
            <div className="muted small gap-top">
              {a.model} · max {money(a.max_budget_usd)} · {a.workspace}
              {a.ask && ` · asks ${a.ask.can_ask.map(num).join(', ')}`}
            </div>
            <div className="tags">
              {a.skills.map((s) => (
                <span key={s} className="tag">{s}</span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </>
  );
}

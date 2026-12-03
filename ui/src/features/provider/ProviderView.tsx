import { api } from '../../api/client';
import { useHarness } from '../../app/HarnessContext';
import { Pill } from '../../components/Pill';
import { ViewHead } from '../../components/Shell';

/** Which AI agent runs the harness agents, and what each one enforces itself. */
export function ProviderView() {
  const { state, act } = useHarness();
  if (!state) return null;
  const caps = Object.keys(state.capabilities);
  return (
    <>
      <ViewHead title="AI agent" note="default saved in harness.local.json" />
      <div className="tbl">
        <table>
          <thead>
            <tr>
              <th>Default</th><th>Provider</th><th>Installed</th><th>Status</th>
              {caps.map((c) => (
                <th key={c} title={state.capabilities[c]}>{c}</th>
              ))}
              <th />
            </tr>
          </thead>
          <tbody>
            {state.providers.map((p) => (
              <tr key={p.name}>
                <td>
                  <input type="radio" name="provider" checked={p.default}
                    onChange={() => act(() => api.settings({ provider: p.name }), `Default AI agent: ${p.name}`)} />
                </td>
                <td className="mono" title={p.label}>{p.name}</td>
                <td>{p.installed ? 'yes' : <span className="muted">no</span>}</td>
                <td>{p.verified ? <Pill tone="ok">verified</Pill> : <Pill tone="warn">unverified</Pill>}</td>
                {caps.map((c) => (
                  <td key={c}>{p.capabilities[c] ? '✓ native' : <span className="muted">harness</span>}</td>
                ))}
                <td>
                  <button className="btn sm" disabled={!p.installed} onClick={() => act(() => api.testProvider(p.name), 'Test started (see Activity)')}>
                    Test
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="note">
        "harness" means the AI agent can't enforce it, so the harness covers it: skills inlined into the prompt, the JSON answer checked with one retry,
        a clone plus a git status check, replayed answers. Add your own agent under "providers" in harness.local.json.
      </p>
    </>
  );
}

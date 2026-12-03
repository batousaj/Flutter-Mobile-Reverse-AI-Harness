import { Handle, Position, type Node, type NodeProps } from '@xyflow/react';
import { StatusPill, statusTone } from '../../../components/Pill';
import { num, ROLE, short } from '../../../lib/agents';
import { duration, money } from '../../../lib/format';
import type { StepView } from '../flowModel';

export type AgentNodeData = { view: StepView; asked: number; answered: number; picked: boolean };
export type AgentNodeType = Node<AgentNodeData, 'agent'>;

// Every handle exists as both source and target: an ask link is drawn from the
// asker, an input link into the next step, and they attach at fixed points.
const HANDLES: { id: string; position: Position; style: React.CSSProperties }[] = [
  { id: 'top-l', position: Position.Top, style: { left: '26%' } },
  { id: 'top-r', position: Position.Top, style: { left: '74%' } },
  { id: 'left', position: Position.Left, style: {} },
  { id: 'right', position: Position.Right, style: {} },
  { id: 'bottom', position: Position.Bottom, style: {} },
  { id: 'bottom-l', position: Position.Bottom, style: { left: '8%' } },
  { id: 'bottom-r', position: Position.Bottom, style: { left: '92%' } },
];

export function Handles() {
  return (
    <>
      {HANDLES.flatMap((h) => [
        <Handle key={`s-${h.id}`} id={h.id} type="source" position={h.position} style={h.style} className="hidden-handle" isConnectable={false} />,
        <Handle key={`t-${h.id}`} id={h.id} type="target" position={h.position} style={h.style} className="hidden-handle" isConnectable={false} />,
      ])}
    </>
  );
}

export function AgentNode({ data }: NodeProps<AgentNodeType>) {
  const { view, asked, answered, picked } = data;
  const r = view.run;
  return (
    <div className={`agent-node tone-${statusTone(view.status)} ${picked ? 'picked' : ''} ${view.status === 'running' ? 'running' : ''} ${view.status === 'waiting' ? 'faded' : ''}`}>
      <Handles />
      <div className="an-head">
        <span className="an-num">{num(view.agent)}</span>
        <StatusPill status={view.status} />
      </div>
      <div className="an-name">{short(view.agent)}</div>
      <div className="an-role">{ROLE[view.agent]}</div>
      <div className="an-foot">
        <span className="mono">{r ? `${money(r.cost_usd)} · ${duration(r.duration_sec) || '…'}` : view.status === 'running' ? 'running…' : 'not run yet'}</span>
        {asked > 0 && <span className="chip ask">asked {asked}</span>}
        {answered > 0 && <span className="chip ask">answered {answered}</span>}
      </div>
    </div>
  );
}

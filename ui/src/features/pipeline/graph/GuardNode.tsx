import { Handle, Position, type Node, type NodeProps } from '@xyflow/react';
import { StatusPill, statusTone } from '../../../components/Pill';

export type GuardNodeData = { verdict: string | null; running: boolean; faded?: boolean };
export type GuardNodeType = Node<GuardNodeData, 'guard'>;

/** 05 Output Guard's verdict on the step above it. */
export function GuardNode({ data }: NodeProps<GuardNodeType>) {
  const tone = data.running ? 'run' : data.verdict ? statusTone(data.verdict) : 'idle';
  return (
    <div className={`guard-node tone-${tone} ${data.running ? 'running' : ''} ${data.faded ? 'faded' : ''}`}>
      <Handle id="top" type="target" position={Position.Top} className="hidden-handle" isConnectable={false} />
      <span className="gn-label">05 Guard</span>
      {data.running ? <StatusPill status="running" /> : data.verdict ? <StatusPill status={data.verdict} /> : <span className="muted">—</span>}
    </div>
  );
}

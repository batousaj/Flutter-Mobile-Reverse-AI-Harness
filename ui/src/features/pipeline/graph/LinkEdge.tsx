import { BaseEdge, EdgeLabelRenderer, getStraightPath, type Edge, type EdgeProps } from '@xyflow/react';

export type LinkKind = 'input' | 'ask' | 'guard' | 'sequence';

export type LinkEdgeData = {
  kind: LinkKind;
  shape: 'straight' | 'arc-up' | 'arc-down';
  height?: number;
  label?: string;
  live?: boolean; // the agent on this link is working right now
  picked?: boolean;
  dim?: boolean; // another link is picked
  faded?: boolean; // the step on this link has not run yet
  onPick?: () => void;
};
export type LinkEdgeType = Edge<LinkEdgeData, 'link'>;

const COLOR: Record<LinkKind, string> = {
  input: 'var(--wire)',
  ask: 'var(--accent)',
  guard: 'var(--ok)',
  sequence: 'var(--muted)',
};

/**
 * One edge type for the whole chart: straight links between neighbours, and
 * arcs (a cubic curve rising or dropping by `height`) for links that skip steps.
 */
export function LinkEdge({ id, sourceX, sourceY, targetX, targetY, data, markerStart, markerEnd }: EdgeProps<LinkEdgeType>) {
  const d = data!;
  let path: string;
  let lx: number;
  let ly: number;
  if (d.shape === 'straight') {
    [path, lx, ly] = getStraightPath({ sourceX, sourceY, targetX, targetY });
  } else {
    const dir = d.shape === 'arc-up' ? -1 : 1;
    const h = (d.height ?? 80) * dir;
    path = `M ${sourceX},${sourceY} C ${sourceX},${sourceY + h} ${targetX},${targetY + h} ${targetX},${targetY}`;
    lx = (sourceX + targetX) / 2;
    ly = (sourceY + targetY) / 2 + 0.75 * h; // the curve's midpoint
  }
  const color = COLOR[d.kind];
  const dashed = d.kind !== 'input';
  const style: React.CSSProperties = {
    stroke: color,
    strokeWidth: d.picked ? 3.5 : d.kind === 'guard' || d.kind === 'sequence' ? 1.5 : 2.2,
    strokeDasharray: d.kind === 'guard' ? '2 4' : dashed ? '7 5' : d.live ? '8 5' : undefined,
    opacity: d.faded ? 0.18 : d.dim ? 0.35 : 1,
    animation: d.live ? 'edge-flow 0.7s linear infinite' : undefined,
  };
  return (
    <>
      <BaseEdge id={id} path={path} style={style} markerStart={markerStart} markerEnd={markerEnd} interactionWidth={18} />
      {d.label && (
        <EdgeLabelRenderer>
          <div
            className={`edge-label ${d.kind} ${d.picked ? 'picked' : ''} ${d.dim ? 'dim' : ''} ${d.faded ? 'faded' : ''} ${d.onPick ? 'clickable nodrag nopan' : ''}`}
            style={{ transform: `translate(-50%, -50%) translate(${lx}px, ${ly}px)` }}
            onClick={d.onPick}
          >
            {d.label}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  );
}

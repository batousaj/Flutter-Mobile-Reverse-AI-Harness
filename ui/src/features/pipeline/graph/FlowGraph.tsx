import { useEffect, useMemo } from 'react';
import { Background, Controls, MarkerType, ReactFlow, useNodesState, useReactFlow, useStore, type Edge, type Node } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { num } from '../../../lib/agents';
import { ASK_LINKS, askCount, INPUT_LINKS, linkId, SEQUENCE_LINKS, type StepView } from '../flowModel';
import { AgentNode, type AgentNodeType } from './AgentNode';
import { GuardNode, type GuardNodeType } from './GuardNode';
import { LinkEdge, type LinkEdgeType } from './LinkEdge';

const FIT = { padding: 0.04, maxZoom: 1.1 };

/** Re-fits the chart when its box changes size (window resize, sidebar dragged wider). */
function FitOnResize() {
  const { fitView } = useReactFlow();
  const width = useStore((s) => s.width);
  const height = useStore((s) => s.height);
  useEffect(() => {
    if (width && height) fitView(FIT);
  }, [width, height, fitView]);
  return null;
}

const nodeTypes = { agent: AgentNode, guard: GuardNode };
const edgeTypes = { link: LinkEdge };

// Layout: the steps in one row, each step's guard under it; arcs above the
// row are questions, the arc below is the input that skips 02.
const COL = 268;
const ROW_Y = 200;
const GUARD_Y = ROW_Y + 180;
const GUARD_W = 148;
const NODE_W = 214;

const arrow = (color: string) => ({ type: MarkerType.ArrowClosed, color, width: 16, height: 16 });

interface Props {
  flow: string[];
  views: Record<string, StepView>;
  pickedStep: string;
  onPickStep: (agent: string) => void;
  pickedLink: string | null;
  onPickLink: (id: string | null) => void;
}

export function FlowGraph({ flow, views, pickedStep, onPickStep, pickedLink, onPickLink }: Props) {

  const computed = useMemo<Node[]>(() => {
    const nodes: Node[] = [];
    flow.forEach((agent, i) => {
      const v = views[agent];
      if (!v) return;
      nodes.push({
        id: agent,
        type: 'agent',
        position: { x: i * COL, y: ROW_Y },
        data: { view: v, asked: v.run?.questions ?? 0, answered: v.run?.answers ?? 0, picked: agent === pickedStep },
      } satisfies AgentNodeType);
      nodes.push({
        id: `guard:${agent}`,
        type: 'guard',
        position: { x: i * COL + (NODE_W - GUARD_W) / 2, y: GUARD_Y },
        data: { verdict: v.guard === 'running' ? null : v.guard, running: v.guard === 'running', faded: v.status === 'waiting' },
        draggable: false,
        selectable: false,
      } satisfies GuardNodeType);
    });
    return nodes;
  }, [flow, views, pickedStep]);

  // Refresh the data, but keep what React Flow measured and where the user dragged
  // each card (a node without its measured size is not drawn).
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>(computed);
  useEffect(() => {
    setNodes((prev) => {
      const byId = new Map(prev.map((p) => [p.id, p]));
      return computed.map((n) => {
        const old = byId.get(n.id);
        let position = old?.position ?? n.position;
        if (n.type === 'guard') {
          const owner = byId.get(n.id.slice('guard:'.length));
          if (owner) position = { x: owner.position.x + (NODE_W - GUARD_W) / 2, y: owner.position.y + (GUARD_Y - ROW_Y) };
        }
        return old ? { ...old, data: n.data, position } : n;
      });
    });
  }, [computed, setNodes]);

  const edges = useMemo<Edge[]>(() => {
    const running = (a: string) => views[a]?.status === 'running';
    const idle = (a: string) => !views[a] || views[a].status === 'waiting';
    const list: LinkEdgeType[] = [];
    for (const l of INPUT_LINKS) {
      list.push({
        id: `in:${linkId(l)}`,
        type: 'link',
        source: l.from,
        target: l.to,
        sourceHandle: l.arc ? 'bottom-r' : 'right',
        targetHandle: l.arc ? 'bottom-l' : 'left',
        markerEnd: arrow('var(--wire)'),
        // Neighbours are too close for a label; the legend explains the blue arrows.
        data: { kind: 'input', shape: l.arc ? 'arc-down' : 'straight', height: 175, label: l.arc ? `${l.label} (--input)` : undefined, live: running(l.to), faded: idle(l.to) },
      });
    }
    for (const [from, to] of SEQUENCE_LINKS) {
      list.push({
        id: `seq:${from}>${to}`,
        type: 'link',
        source: from,
        target: to,
        sourceHandle: 'right',
        targetHandle: 'left',
        markerEnd: arrow('var(--muted)'),
        data: { kind: 'sequence', shape: 'straight', faded: idle(to) },
      });
    }
    for (const l of ASK_LINKS) {
      const id = linkId(l);
      const n = askCount(views, l);
      list.push({
        id: `ask:${id}`,
        type: 'link',
        source: l.from,
        target: l.to,
        sourceHandle: l.fromHandle,
        targetHandle: l.toHandle,
        markerStart: arrow('var(--accent)'),
        markerEnd: arrow('var(--accent)'),
        data: {
          kind: 'ask',
          shape: 'arc-up',
          height: l.height,
          label: `${num(l.from)} asks ${num(l.to)}${n ? ` · ${n} question${n > 1 ? 's' : ''}` : ''}`,
          live: running(l.from),
          faded: idle(l.from),
          picked: pickedLink === id,
          dim: Boolean(pickedLink && pickedLink !== id),
          onPick: () => onPickLink(pickedLink === id ? null : id),
        },
      });
    }
    for (const agent of flow) {
      list.push({
        id: `guard:${agent}`,
        type: 'link',
        source: agent,
        target: `guard:${agent}`,
        sourceHandle: 'bottom',
        targetHandle: 'top',
        markerEnd: arrow('var(--ok)'),
        data: { kind: 'guard', shape: 'straight', live: views[agent]?.guard === 'running', faded: idle(agent) },
      });
    }
    return list;
  }, [flow, views, pickedLink, onPickLink]);

  return (
    <div className="graph">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onNodesChange={onNodesChange}
        onNodeClick={(_, n) => n.type === 'agent' && onPickStep(n.id)}
        onEdgeClick={(_, e) => {
          const d = (e as LinkEdgeType).data;
          if (d?.onPick) d.onPick();
        }}
        onPaneClick={() => onPickLink(null)}
        colorMode="dark"
        fitView
        fitViewOptions={FIT}
        minZoom={0.35}
        maxZoom={1.75}
        zoomOnScroll={false}
        preventScrolling={false}
        nodesConnectable={false}
        edgesFocusable={false}
      >
        <Background gap={20} size={1} />
        <Controls showInteractive={false} position="bottom-right" />
        <FitOnResize />
      </ReactFlow>
    </div>
  );
}

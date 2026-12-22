import { useCallback, useMemo, useRef, useState } from "react";
import {
  Activity,
  Bot,
  Box,
  Cpu,
  Database,
  Download,
  FileCode2,
  Gauge,
  Globe,
  HardDrive,
  Layers,
  Link2,
  Maximize2,
  Minimize2,
  Monitor,
  Network,
  Plus,
  Radio,
  Redo2,
  RotateCcw,
  Server,
  Shield,
  Sparkles,
  StickyNote,
  Trash2,
  Undo2,
  Webhook,
  Workflow,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

export type NodeAccent = "violet" | "sky" | "amber" | "emerald" | "rose" | "slate";
export type EdgeStyle = "solid" | "dashed" | "dotted";

export interface DiagramNode {
  id: string;
  type: string;
  label: string;
  subtitle: string;
  x: number;
  y: number;
  width?: number;
  height?: number;
  color: NodeAccent;
}

export interface DiagramEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  style: EdgeStyle;
  bidirectional?: boolean;
  curved?: boolean;
}

export interface NodeDiagramState {
  nodes: DiagramNode[];
  edges: DiagramEdge[];
}

export function parseDiagramState(
  raw: string | null | undefined,
  fallback?: NodeDiagramState
): NodeDiagramState {
  if (raw && raw.trim()) {
    try {
      const parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.nodes) && Array.isArray(parsed.edges)) {
        return { nodes: parsed.nodes, edges: parsed.edges };
      }
    } catch {
      // ignore invalid json
    }
  }
  if (fallback && Array.isArray(fallback.nodes) && Array.isArray(fallback.edges)) {
    return {
      nodes: fallback.nodes.map((n) => ({ ...n })),
      edges: fallback.edges.map((e) => ({ ...e })),
    };
  }
  return { nodes: [], edges: [] };
}

interface NodeCatalogEntry {
  type: string;
  label: string;
  defaultSub: string;
  category: "Edge" | "Traffic" | "Compute & AI" | "Data" | "Async" | "Groups";
  color: NodeAccent;
  icon: typeof Server;
  isZone?: boolean;
  isNote?: boolean;
}

export const NODE_CATALOG: NodeCatalogEntry[] = [
  // Edge
  { type: "client", label: "Client / App", defaultSub: "Users / SDK", category: "Edge", color: "sky", icon: Monitor },
  { type: "cdn", label: "CDN / Edge", defaultSub: "Global PoP", category: "Edge", color: "sky", icon: Globe },
  // Traffic
  { type: "gateway", label: "API Gateway", defaultSub: "Auth + Route", category: "Traffic", color: "violet", icon: Network },
  { type: "proxy", label: "L7 Proxy / LB", defaultSub: "EWMA / H2", category: "Traffic", color: "violet", icon: Layers },
  { type: "ratelimiter", label: "Rate Limiter", defaultSub: "RPM / TPM", category: "Traffic", color: "amber", icon: Gauge },
  { type: "firewall", label: "Guardrail / WAF", defaultSub: "PII / SSRF", category: "Traffic", color: "rose", icon: Shield },
  // Compute & AI
  { type: "service", label: "Service", defaultSub: "Stateless API", category: "Compute & AI", color: "emerald", icon: Server },
  { type: "worker", label: "Worker Pool", defaultSub: "Async jobs", category: "Compute & AI", color: "amber", icon: Cpu },
  { type: "sandbox", label: "Sandbox / VM", defaultSub: "cgroup / ns", category: "Compute & AI", color: "rose", icon: Box },
  { type: "llm", label: "LLM / GPU", defaultSub: "vLLM / Cloud", category: "Compute & AI", color: "violet", icon: Sparkles },
  { type: "agent", label: "Agent Runtime", defaultSub: "Durable loop", category: "Compute & AI", color: "violet", icon: Bot },
  { type: "router", label: "Model Router", defaultSub: "KV-aware", category: "Compute & AI", color: "sky", icon: Workflow },
  // Data
  { type: "cache", label: "Redis / Cache", defaultSub: "In-memory", category: "Data", color: "amber", icon: HardDrive },
  { type: "database", label: "SQL / Postgres", defaultSub: "Primary + RO", category: "Data", color: "emerald", icon: Database },
  { type: "vectordb", label: "Vector DB", defaultSub: "HNSW / ANN", category: "Data", color: "sky", icon: Database },
  { type: "storage", label: "Object Store", defaultSub: "S3 / Blobs", category: "Data", color: "slate", icon: HardDrive },
  { type: "timeseries", label: "Time-Series", defaultSub: "WAL / Rollups", category: "Data", color: "emerald", icon: Activity },
  // Async
  { type: "queue", label: "Queue / Kafka", defaultSub: "Buffered bus", category: "Async", color: "amber", icon: Layers },
  { type: "stream", label: "SSE / Stream", defaultSub: "Live fan-out", category: "Async", color: "sky", icon: Radio },
  { type: "webhook", label: "Webhook / DLQ", defaultSub: "Retry + HMAC", category: "Async", color: "rose", icon: Webhook },
  { type: "registry", label: "Registry / Cfg", defaultSub: "Versions", category: "Async", color: "violet", icon: FileCode2 },
  // Groups & Notes
  { type: "zone", label: "VPC / Cluster", defaultSub: "Boundary group", category: "Groups", color: "slate", icon: Box, isZone: true },
  { type: "note", label: "Note / Metric", defaultSub: "Add tradeoff...", category: "Groups", color: "amber", icon: StickyNote, isNote: true },
];

const CATALOG_MAP = new Map(NODE_CATALOG.map((c) => [c.type, c]));

const ACCENT_COLORS: Record<NodeAccent, { stroke: string; badge: string; bg: string }> = {
  violet: { stroke: "#a855f7", badge: "#c084fc", bg: "rgba(168,85,247,0.12)" },
  sky: { stroke: "#38bdf8", badge: "#38bdf8", bg: "rgba(56,189,248,0.12)" },
  amber: { stroke: "#ffa116", badge: "#ffa116", bg: "rgba(255,161,22,0.12)" },
  emerald: { stroke: "#10b981", badge: "#34d399", bg: "rgba(16,185,129,0.12)" },
  rose: { stroke: "#f43f5e", badge: "#fb7185", bg: "rgba(244,63,94,0.12)" },
  slate: { stroke: "#94a3b8", badge: "#94a3b8", bg: "rgba(148,163,184,0.12)" },
};

const CATEGORIES: NodeCatalogEntry["category"][] = [
  "Edge",
  "Traffic",
  "Compute & AI",
  "Data",
  "Async",
  "Groups",
];

const DEFAULT_NODE_W = 148;
const DEFAULT_NODE_H = 58;
const ZONE_DEFAULT_W = 280;
const ZONE_DEFAULT_H = 190;

function nodeBounds(n: DiagramNode) {
  const entry = CATALOG_MAP.get(n.type);
  const w = n.width ?? (entry?.isZone ? ZONE_DEFAULT_W : DEFAULT_NODE_W);
  const h = n.height ?? (entry?.isZone ? ZONE_DEFAULT_H : DEFAULT_NODE_H);
  return { x: n.x, y: n.y, w, h, cx: n.x + w / 2, cy: n.y + h / 2 };
}

function edgeEndpoints(a: DiagramNode, b: DiagramNode) {
  const ba = nodeBounds(a);
  const bb = nodeBounds(b);
  const dx = bb.cx - ba.cx;
  const dy = bb.cy - ba.cy;

  if (Math.abs(dx) >= Math.abs(dy)) {
    const startX = dx >= 0 ? ba.x + ba.w : ba.x;
    const endX = dx >= 0 ? bb.x : bb.x + bb.w;
    return { x1: startX, y1: ba.cy, x2: endX, y2: bb.cy, horizontal: true };
  }
  const startY = dy >= 0 ? ba.y + ba.h : ba.y;
  const endY = dy >= 0 ? bb.y : bb.y + bb.h;
  return { x1: ba.cx, y1: startY, x2: bb.cx, y2: endY, horizontal: false };
}

import type { Theme } from "../context/AppContext";

interface NodeArrowCanvasProps {
  value: NodeDiagramState;
  onChange: (next: NodeDiagramState) => void;
  starterDiagram?: NodeDiagramState;
  theme: Theme;
  onHide?: () => void;
}

export function NodeArrowCanvas({
  value,
  onChange,
  starterDiagram,
  theme,
  onHide,
}: NodeArrowCanvasProps) {
  const svgRef = useRef<SVGSVGElement>(null);

  const [paletteOpen, setPaletteOpen] = useState(true);
  const [paletteCategory, setPaletteCategory] =
    useState<NodeCatalogEntry["category"]>("Compute & AI");
  const [connectMode, setConnectMode] = useState(false);
  const [connectSourceId, setConnectSourceId] = useState<string | null>(null);
  const [newEdgeStyle, setNewEdgeStyle] = useState<EdgeStyle>("solid");
  const [newEdgeBidi, setNewEdgeBidi] = useState(false);

  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);

  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [expanded, setExpanded] = useState(false);

  const [undoStack, setUndoStack] = useState<NodeDiagramState[]>([]);
  const [redoStack, setRedoStack] = useState<NodeDiagramState[]>([]);

  const dragRef = useRef<{
    kind: "node" | "pan";
    nodeId?: string;
    startClientX: number;
    startClientY: number;
    origX: number;
    origY: number;
    pushedUndo: boolean;
  } | null>(null);

  const pushHistory = useCallback((snap: NodeDiagramState) => {
    setUndoStack((prev) => [
      ...prev.slice(-39),
      {
        nodes: snap.nodes.map((n) => ({ ...n })),
        edges: snap.edges.map((e) => ({ ...e })),
      },
    ]);
    setRedoStack([]);
  }, []);

  const selectedNode = useMemo(
    () => value.nodes.find((n) => n.id === selectedNodeId) ?? null,
    [value.nodes, selectedNodeId]
  );
  const selectedEdge = useMemo(
    () => value.edges.find((e) => e.id === selectedEdgeId) ?? null,
    [value.edges, selectedEdgeId]
  );

  // Zones render behind regular nodes
  const orderedNodes = useMemo(() => {
    const zones = value.nodes.filter((n) => CATALOG_MAP.get(n.type)?.isZone);
    const others = value.nodes.filter((n) => !CATALOG_MAP.get(n.type)?.isZone);
    return [...zones, ...others];
  }, [value.nodes]);

  const handleAddNode = (entry: NodeCatalogEntry) => {
    pushHistory(value);
    const offset = (value.nodes.length % 6) * 26;
    const x = Math.round((80 + offset - pan.x) / zoom / 16) * 16;
    const y = Math.round((64 + offset - pan.y) / zoom / 16) * 16;
    const id = `node-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`;
    const created: DiagramNode = {
      id,
      type: entry.type,
      label: entry.label,
      subtitle: entry.defaultSub,
      x: Math.max(16, x),
      y: Math.max(16, y),
      ...(entry.isZone ? { width: ZONE_DEFAULT_W, height: ZONE_DEFAULT_H } : {}),
      color: entry.color,
    };
    onChange({ nodes: [...value.nodes, created], edges: value.edges });
    setSelectedNodeId(id);
    setSelectedEdgeId(null);
  };

  const handleNodePointerDown = (e: React.PointerEvent, node: DiagramNode) => {
    e.stopPropagation();

    if (connectMode) {
      if (!connectSourceId) {
        setConnectSourceId(node.id);
      } else if (connectSourceId === node.id) {
        setConnectSourceId(null);
      } else {
        pushHistory(value);
        const edgeId = `edge-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`;
        const created: DiagramEdge = {
          id: edgeId,
          source: connectSourceId,
          target: node.id,
          label: newEdgeStyle === "dashed" ? "async" : newEdgeStyle === "dotted" ? "metrics" : "HTTP",
          style: newEdgeStyle,
          bidirectional: newEdgeBidi,
          curved: true,
        };
        onChange({ nodes: value.nodes, edges: [...value.edges, created] });
        setConnectSourceId(null);
        setSelectedNodeId(null);
        setSelectedEdgeId(edgeId);
      }
      return;
    }

    setSelectedNodeId(node.id);
    setSelectedEdgeId(null);
    dragRef.current = {
      kind: "node",
      nodeId: node.id,
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: node.x,
      origY: node.y,
      pushedUndo: false,
    };
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
  };

  const handleBgPointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    if (e.target !== e.currentTarget) return;
    setSelectedNodeId(null);
    setSelectedEdgeId(null);
    setConnectSourceId(null);
    dragRef.current = {
      kind: "pan",
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: pan.x,
      origY: pan.y,
      pushedUndo: false,
    };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent) => {
    const drag = dragRef.current;
    if (!drag) return;
    const dx = e.clientX - drag.startClientX;
    const dy = e.clientY - drag.startClientY;

    if (drag.kind === "pan") {
      setPan({ x: drag.origX + dx, y: drag.origY + dy });
      return;
    }

    if (drag.kind === "node" && drag.nodeId) {
      if (!drag.pushedUndo && (Math.abs(dx) > 3 || Math.abs(dy) > 3)) {
        pushHistory(value);
        drag.pushedUndo = true;
      }
      const nx = Math.round((drag.origX + dx / zoom) / 8) * 8;
      const ny = Math.round((drag.origY + dy / zoom) / 8) * 8;
      onChange({
        nodes: value.nodes.map((n) =>
          n.id === drag.nodeId ? { ...n, x: nx, y: ny } : n
        ),
        edges: value.edges,
      });
    }
  };

  const handlePointerUp = () => {
    dragRef.current = null;
  };

  const updateSelectedNode = (patch: Partial<DiagramNode>) => {
    if (!selectedNodeId) return;
    onChange({
      nodes: value.nodes.map((n) => (n.id === selectedNodeId ? { ...n, ...patch } : n)),
      edges: value.edges,
    });
  };

  const updateSelectedEdge = (patch: Partial<DiagramEdge>) => {
    if (!selectedEdgeId) return;
    onChange({
      nodes: value.nodes,
      edges: value.edges.map((e) => (e.id === selectedEdgeId ? { ...e, ...patch } : e)),
    });
  };

  const deleteSelected = () => {
    if (selectedNodeId) {
      pushHistory(value);
      onChange({
        nodes: value.nodes.filter((n) => n.id !== selectedNodeId),
        edges: value.edges.filter(
          (e) => e.source !== selectedNodeId && e.target !== selectedNodeId
        ),
      });
      setSelectedNodeId(null);
    } else if (selectedEdgeId) {
      pushHistory(value);
      onChange({
        nodes: value.nodes,
        edges: value.edges.filter((e) => e.id !== selectedEdgeId),
      });
      setSelectedEdgeId(null);
    }
  };

  const handleUndo = () => {
    if (undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setRedoStack((r) => [...r, value]);
    onChange(prev);
  };

  const handleRedo = () => {
    if (redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((u) => [...u, value]);
    onChange(next);
  };

  const handleLoadStarter = () => {
    if (!starterDiagram) return;
    pushHistory(value);
    onChange({
      nodes: starterDiagram.nodes.map((n) => ({ ...n })),
      edges: starterDiagram.edges.map((e) => ({ ...e })),
    });
    setPan({ x: 0, y: 0 });
    setZoom(1);
    setSelectedNodeId(null);
    setSelectedEdgeId(null);
  };

  const handleClear = () => {
    if (value.nodes.length === 0 && value.edges.length === 0) return;
    pushHistory(value);
    onChange({ nodes: [], edges: [] });
    setSelectedNodeId(null);
    setSelectedEdgeId(null);
  };

  const handleExportSvg = () => {
    const svgEl = svgRef.current;
    if (!svgEl) return;
    const serialized = new XMLSerializer().serializeToString(svgEl);
    const blob = new Blob([serialized], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.download = "4son-architecture-diagram.svg";
    link.href = url;
    link.click();
    URL.revokeObjectURL(url);
  };

  const nodeById = useMemo(
    () => new Map(value.nodes.map((n) => [n.id, n])),
    [value.nodes]
  );

  const isDark = theme !== "light";
  const isOled = theme === "oled";
  const canvasCardBg = isOled ? "#0b0b0d" : isDark ? "#26262a" : "#ffffff";
  const canvasBg = isOled ? "#000000" : isDark ? "#1b1b1e" : "#f1f5f9";
  const textMain = isOled ? "#f4f4f6" : isDark ? "#eff1f6" : "#0f172a";
  const textSub = isDark ? "#a1a1aa" : "#475569";
  const edgeStroke = isDark ? "#94a3b8" : "#64748b";

  const body = (
    <div
      className={`flex flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] ${
        expanded ? "h-[88vh] w-[94vw] max-w-6xl shadow-2xl" : "h-full"
      }`}
    >
      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-1.5 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-bold text-[#c084fc]">
            Node-Arrow
          </span>

          <button
            type="button"
            onClick={() => setPaletteOpen((o) => !o)}
            className={`flex cursor-pointer items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors ${
              paletteOpen
                ? "border-[#a855f7]/45 bg-[#a855f7]/15 text-[#c084fc]"
                : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Plus className="h-3 w-3" />
            <span>Components</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setConnectMode((c) => !c);
              setConnectSourceId(null);
            }}
            className={`flex cursor-pointer items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors ${
              connectMode
                ? "border-[#38bdf8] bg-[#38bdf8]/20 text-[#38bdf8]"
                : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Link2 className="h-3 w-3" />
            <span>{connectMode ? (connectSourceId ? "Click Target" : "Click Source") : "Connect"}</span>
          </button>

          {connectMode && (
            <div className="flex items-center gap-1 rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-1 py-0.5 text-[10px]">
              {(["solid", "dashed", "dotted"] as EdgeStyle[]).map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => setNewEdgeStyle(st)}
                  className={`cursor-pointer rounded px-1.5 py-0.5 capitalize ${
                    newEdgeStyle === st
                      ? "bg-[#38bdf8]/20 font-semibold text-[#38bdf8]"
                      : "text-[var(--text-muted)]"
                  }`}
                >
                  {st}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setNewEdgeBidi((b) => !b)}
                title="Bidirectional arrow"
                className={`cursor-pointer rounded px-1.5 py-0.5 font-mono ${
                  newEdgeBidi
                    ? "bg-[#38bdf8]/20 font-semibold text-[#38bdf8]"
                    : "text-[var(--text-muted)]"
                }`}
              >
                ↔
              </button>
            </div>
          )}

          {starterDiagram && starterDiagram.nodes.length > 0 && (
            <button
              type="button"
              onClick={handleLoadStarter}
              title="Load question's starter architecture skeleton"
              className="flex cursor-pointer items-center gap-1 rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              <RotateCcw className="h-3 w-3" />
              <span className="hidden sm:inline">Starter</span>
            </button>
          )}
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(0.5, Math.round((z - 0.15) * 100) / 100))}
            title="Zoom out"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <span className="font-mono text-[10px] text-[var(--text-muted)]">
            {Math.round(zoom * 100)}%
          </span>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(1.6, Math.round((z + 0.15) * 100) / 100))}
            title="Zoom in"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleUndo}
            disabled={undoStack.length === 0}
            title="Undo"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-35"
          >
            <Undo2 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleRedo}
            disabled={redoStack.length === 0}
            title="Redo"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-35"
          >
            <Redo2 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleExportSvg}
            title="Export SVG"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
          >
            <Download className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleClear}
            disabled={value.nodes.length === 0}
            title="Clear diagram"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--hard)]/15 hover:text-[var(--hard)] disabled:opacity-35"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            title={expanded ? "Exit fullscreen" : "Expand diagram"}
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
          >
            {expanded ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
          {onHide && !expanded && (
            <button
              type="button"
              onClick={onHide}
              className="ml-0.5 cursor-pointer rounded px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              Hide
            </button>
          )}
        </div>
      </div>

      {/* Categorized Component Palette */}
      {paletteOpen && (
        <div className="border-b border-[var(--border-default)] bg-[var(--bg-surface)] px-2.5 py-1.5">
          <div className="mb-1.5 flex flex-wrap items-center gap-1">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setPaletteCategory(cat)}
                className={`cursor-pointer rounded px-2 py-0.5 text-[10px] font-semibold transition-colors ${
                  paletteCategory === cat
                    ? "bg-[#a855f7]/20 text-[#c084fc]"
                    : "text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {NODE_CATALOG.filter((c) => c.category === paletteCategory).map((entry) => {
              const Icon = entry.icon;
              const accent = ACCENT_COLORS[entry.color];
              return (
                <button
                  key={entry.type}
                  type="button"
                  onClick={() => handleAddNode(entry)}
                  className="flex cursor-pointer items-center gap-1.5 rounded-md border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2 py-1 text-[11px] font-medium text-[var(--text-primary)] transition-colors hover:border-[#a855f7]/60 hover:bg-[var(--bg-surface-hover)]"
                >
                  <Icon className="h-3 w-3 shrink-0" style={{ color: accent.badge }} />
                  <span>{entry.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Inline Selection Inspector (Node or Edge) */}
      {(selectedNode || selectedEdge) && (
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border-default)] bg-[#a855f7]/8 px-2.5 py-1.5 text-[11px]">
          {selectedNode && (
            <>
              <input
                type="text"
                value={selectedNode.label}
                onChange={(e) => updateSelectedNode({ label: e.target.value })}
                aria-label="Node label"
                placeholder="Label"
                className="w-32 rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] font-semibold text-[var(--text-primary)] focus:border-[#a855f7] focus:outline-none"
              />
              <input
                type="text"
                value={selectedNode.subtitle}
                onChange={(e) => updateSelectedNode({ subtitle: e.target.value })}
                aria-label="Node subtitle"
                placeholder="Subtitle / SLO"
                className="w-32 rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)] focus:border-[#a855f7] focus:outline-none"
              />
              <div className="flex items-center gap-1">
                {(Object.keys(ACCENT_COLORS) as NodeAccent[]).map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => updateSelectedNode({ color: c })}
                    title={`Accent: ${c}`}
                    className={`h-3.5 w-3.5 cursor-pointer rounded-full ${
                      selectedNode.color === c ? "ring-2 ring-[var(--text-primary)]" : ""
                    }`}
                    style={{ backgroundColor: ACCENT_COLORS[c].stroke }}
                  />
                ))}
              </div>
              {CATALOG_MAP.get(selectedNode.type)?.isZone && (
                <div className="flex items-center gap-1 font-mono text-[10px]">
                  <button
                    type="button"
                    onClick={() =>
                      updateSelectedNode({
                        width: (selectedNode.width ?? ZONE_DEFAULT_W) + 40,
                        height: (selectedNode.height ?? ZONE_DEFAULT_H) + 30,
                      })
                    }
                    className="cursor-pointer rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-1.5 py-0.5"
                  >
                    +Size
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      updateSelectedNode({
                        width: Math.max(160, (selectedNode.width ?? ZONE_DEFAULT_W) - 40),
                        height: Math.max(110, (selectedNode.height ?? ZONE_DEFAULT_H) - 30),
                      })
                    }
                    className="cursor-pointer rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-1.5 py-0.5"
                  >
                    -Size
                  </button>
                </div>
              )}
              <button
                type="button"
                onClick={() => {
                  setConnectMode(true);
                  setConnectSourceId(selectedNode.id);
                }}
                className="flex cursor-pointer items-center gap-1 rounded border border-[#38bdf8]/40 bg-[#38bdf8]/15 px-2 py-0.5 text-[10px] font-semibold text-[#38bdf8]"
              >
                <Link2 className="h-3 w-3" />
                Connect from here
              </button>
            </>
          )}

          {selectedEdge && (
            <>
              <span className="font-semibold text-[#c084fc]">Arrow:</span>
              <input
                type="text"
                value={selectedEdge.label}
                onChange={(e) => updateSelectedEdge({ label: e.target.value })}
                aria-label="Arrow label"
                placeholder="Edge label (e.g. SSE, 429)"
                className="w-40 rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] text-[var(--text-primary)] focus:border-[#a855f7] focus:outline-none"
              />
              {(["solid", "dashed", "dotted"] as EdgeStyle[]).map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => updateSelectedEdge({ style: st })}
                  className={`cursor-pointer rounded border px-1.5 py-0.5 text-[10px] capitalize ${
                    selectedEdge.style === st
                      ? "border-[#a855f7] bg-[#a855f7]/20 text-[#c084fc]"
                      : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-muted)]"
                  }`}
                >
                  {st}
                </button>
              ))}
              <button
                type="button"
                onClick={() =>
                  updateSelectedEdge({ bidirectional: !selectedEdge.bidirectional })
                }
                className={`cursor-pointer rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                  selectedEdge.bidirectional
                    ? "border-[#38bdf8] bg-[#38bdf8]/20 text-[#38bdf8]"
                    : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-muted)]"
                }`}
              >
                ↔ Bidi
              </button>
              <button
                type="button"
                onClick={() =>
                  updateSelectedEdge({
                    source: selectedEdge.target,
                    target: selectedEdge.source,
                  })
                }
                className="cursor-pointer rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-1.5 py-0.5 text-[10px] text-[var(--text-secondary)]"
              >
                Flip
              </button>
            </>
          )}

          <button
            type="button"
            onClick={deleteSelected}
            className="ml-auto flex cursor-pointer items-center gap-1 rounded bg-[var(--hard)]/15 px-2 py-0.5 text-[10px] font-semibold text-[var(--hard)] hover:bg-[var(--hard)]/25"
          >
            <Trash2 className="h-3 w-3" />
            Delete
          </button>
        </div>
      )}

      {/* Interactive SVG Diagram Area */}
      <div className="relative min-h-[250px] flex-1 overflow-hidden">
        <svg
          ref={svgRef}
          className={`h-full w-full select-none ${
            connectMode ? "cursor-crosshair" : "cursor-grab active:cursor-grabbing"
          }`}
          style={{ backgroundColor: canvasBg }}
          onPointerDown={handleBgPointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
        >
          <defs>
            <pattern
              id="sd-dot-grid"
              width="20"
              height="20"
              patternUnits="userSpaceOnUse"
            >
              <circle
                cx="2"
                cy="2"
                r="1"
                fill={isDark ? "rgba(255,255,255,0.1)" : "rgba(0,0,0,0.1)"}
              />
            </pattern>
            <marker
              id="sd-arrow"
              viewBox="0 0 10 10"
              refX="8.5"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill={edgeStroke} />
            </marker>
            <marker
              id="sd-arrow-sel"
              viewBox="0 0 10 10"
              refX="8.5"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#a855f7" />
            </marker>
          </defs>

          <rect width="100%" height="100%" fill="url(#sd-dot-grid)" pointerEvents="none" />

          <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
            {/* Edges */}
            {value.edges.map((edge) => {
              const src = nodeById.get(edge.source);
              const dst = nodeById.get(edge.target);
              if (!src || !dst) return null;
              const { x1, y1, x2, y2, horizontal } = edgeEndpoints(src, dst);
              const isSel = edge.id === selectedEdgeId;

              const midX = (x1 + x2) / 2;
              const midY = (y1 + y2) / 2;
              const pathD =
                edge.curved !== false
                  ? horizontal
                    ? `M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`
                    : `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`
                  : `M ${x1} ${y1} L ${x2} ${y2}`;

              const dash =
                edge.style === "dashed"
                  ? "6,4"
                  : edge.style === "dotted"
                  ? "2,4"
                  : undefined;

              return (
                <g
                  key={edge.id}
                  className="cursor-pointer"
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    setSelectedEdgeId(edge.id);
                    setSelectedNodeId(null);
                  }}
                >
                  {/* Fat invisible hit target */}
                  <path d={pathD} fill="none" stroke="transparent" strokeWidth={14} />
                  <path
                    d={pathD}
                    fill="none"
                    stroke={isSel ? "#a855f7" : edgeStroke}
                    strokeWidth={isSel ? 2.4 : 1.7}
                    strokeDasharray={dash}
                    markerEnd={isSel ? "url(#sd-arrow-sel)" : "url(#sd-arrow)"}
                    markerStart={
                      edge.bidirectional
                        ? isSel
                          ? "url(#sd-arrow-sel)"
                          : "url(#sd-arrow)"
                        : undefined
                    }
                  />
                  {edge.label && (
                    <g transform={`translate(${midX}, ${midY})`}>
                      <rect
                        x={-(edge.label.length * 3.4 + 8)}
                        y={-10}
                        width={edge.label.length * 6.8 + 16}
                        height={18}
                        rx={5}
                        fill={canvasBg}
                        stroke={isSel ? "#a855f7" : "rgba(148,163,184,0.35)"}
                        strokeWidth={1}
                      />
                      <text
                        textAnchor="middle"
                        y={3}
                        fill={isSel ? "#c084fc" : textSub}
                        fontSize={10}
                        fontWeight={600}
                        fontFamily="Inter, sans-serif"
                      >
                        {edge.label}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}

            {/* Nodes */}
            {orderedNodes.map((node) => {
              const entry = CATALOG_MAP.get(node.type);
              const accent = ACCENT_COLORS[node.color] ?? ACCENT_COLORS.violet;
              const b = nodeBounds(node);
              const isSel = node.id === selectedNodeId;
              const isConnectSrc = node.id === connectSourceId;

              if (entry?.isZone) {
                return (
                  <g
                    key={node.id}
                    transform={`translate(${b.x}, ${b.y})`}
                    onPointerDown={(e) => handleNodePointerDown(e, node)}
                    className="cursor-move"
                  >
                    <rect
                      width={b.w}
                      height={b.h}
                      rx={12}
                      fill={accent.bg}
                      stroke={isSel || isConnectSrc ? "#a855f7" : accent.stroke}
                      strokeWidth={isSel ? 2.2 : 1.4}
                      strokeDasharray="6,4"
                    />
                    <text
                      x={12}
                      y={20}
                      fill={accent.badge}
                      fontSize={11}
                      fontWeight={700}
                      fontFamily="Inter, sans-serif"
                    >
                      {node.label}
                    </text>
                    <text
                      x={12}
                      y={34}
                      fill={textSub}
                      fontSize={9.5}
                      fontFamily="Inter, sans-serif"
                    >
                      {node.subtitle}
                    </text>
                  </g>
                );
              }

              const isDataCyl =
                node.type === "database" ||
                node.type === "vectordb" ||
                node.type === "timeseries" ||
                node.type === "storage";
              const isNote = entry?.isNote;

              return (
                <g
                  key={node.id}
                  transform={`translate(${b.x}, ${b.y})`}
                  onPointerDown={(e) => handleNodePointerDown(e, node)}
                  className={connectMode ? "cursor-crosshair" : "cursor-move"}
                >
                  <rect
                    width={b.w}
                    height={b.h}
                    rx={isDataCyl ? 14 : isNote ? 4 : 9}
                    fill={isNote ? accent.bg : canvasCardBg}
                    stroke={
                      isConnectSrc
                        ? "#38bdf8"
                        : isSel
                        ? "#ffa116"
                        : accent.stroke
                    }
                    strokeWidth={isSel || isConnectSrc ? 2.4 : 1.5}
                    strokeDasharray={isNote ? "4,2" : undefined}
                  />
                  {/* Top color accent strip for crisp visual hierarchy */}
                  {!isNote && (
                    <rect
                      x={1}
                      y={1}
                      width={b.w - 2}
                      height={5}
                      rx={3}
                      fill={accent.stroke}
                      opacity={0.85}
                    />
                  )}
                  <text
                    x={b.w / 2}
                    y={26}
                    textAnchor="middle"
                    fill={textMain}
                    fontSize={11.5}
                    fontWeight={700}
                    fontFamily="Inter, sans-serif"
                  >
                    {node.label.length > 20 ? `${node.label.slice(0, 19)}…` : node.label}
                  </text>
                  <text
                    x={b.w / 2}
                    y={43}
                    textAnchor="middle"
                    fill={accent.badge}
                    fontSize={9.5}
                    fontWeight={500}
                    fontFamily="JetBrains Mono, ui-monospace, monospace"
                  >
                    {node.subtitle.length > 22
                      ? `${node.subtitle.slice(0, 21)}…`
                      : node.subtitle}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>

        {value.nodes.length === 0 && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <span className="rounded-lg border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)]/85 px-3 py-1.5 text-[11px] text-[var(--text-muted)]">
              Add components above, drag to arrange, or click <strong>Starter</strong> for a skeleton
            </span>
          </div>
        )}
      </div>
    </div>
  );

  if (expanded) {
    return (
      <div
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-[2px]"
        role="dialog"
        aria-modal="true"
        aria-label="Expanded Node-Arrow Architecture Canvas"
        onClick={() => setExpanded(false)}
      >
        <div onClick={(e) => e.stopPropagation()}>{body}</div>
      </div>
    );
  }

  return body;
}

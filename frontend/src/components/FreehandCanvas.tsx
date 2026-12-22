import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  Circle,
  Download,
  Eraser,
  Grid,
  Highlighter,
  Maximize2,
  Minimize2,
  Minus,
  Pen,
  Redo2,
  Square,
  Trash2,
  Type,
  Undo2,
} from "lucide-react";

export type WhiteboardTool =
  | "pen"
  | "highlighter"
  | "line"
  | "arrow"
  | "rect"
  | "ellipse"
  | "text"
  | "eraser";

export interface WhiteboardItem {
  id: string;
  tool: Exclude<WhiteboardTool, "eraser">;
  color: string;
  width: number;
  points: { x: number; y: number }[];
  text?: string;
}

export interface WhiteboardState {
  items: WhiteboardItem[];
}

export function parseWhiteboardState(raw: string | null | undefined): WhiteboardState {
  if (!raw) return { items: [] };
  try {
    const parsed = JSON.parse(raw);
    if (parsed && Array.isArray(parsed.items)) {
      return { items: parsed.items };
    }
  } catch {
    // ignore malformed json
  }
  return { items: [] };
}

const SWATCHES = [
  { id: "ink", dark: "#eff1f6", light: "#0f172a", label: "Ink" },
  { id: "violet", dark: "#c084fc", light: "#9333ea", label: "Violet" },
  { id: "sky", dark: "#38bdf8", light: "#0284c7", label: "Sky" },
  { id: "amber", dark: "#ffa116", light: "#d97706", label: "Amber" },
  { id: "emerald", dark: "#34d399", light: "#059669", label: "Emerald" },
  { id: "rose", dark: "#fb7185", light: "#e11d48", label: "Rose" },
  { id: "yellow", dark: "#fde047", light: "#ca8a04", label: "Yellow" },
  { id: "slate", dark: "#94a3b8", light: "#475569", label: "Slate" },
];

const WIDTHS = [
  { label: "S", value: 2 },
  { label: "M", value: 4 },
  { label: "L", value: 7 },
];

import type { Theme } from "../context/AppContext";

interface FreehandCanvasProps {
  value: WhiteboardState;
  onChange: (next: WhiteboardState) => void;
  theme: Theme;
  onHide?: () => void;
}

function drawItem(
  ctx: CanvasRenderingContext2D,
  item: WhiteboardItem,
  theme: Theme
) {
  if (item.points.length === 0) return;

  const isDark = theme !== "light";

  // Map dynamic "ink" sentinel or preserve explicit hex color
  const resolvedColor =
    item.color === "ink"
      ? isDark
        ? "#eff1f6"
        : "#0f172a"
      : item.color;

  ctx.save();
  ctx.strokeStyle = resolvedColor;
  ctx.fillStyle = resolvedColor;
  ctx.lineWidth = item.tool === "highlighter" ? item.width * 4 : item.width;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (item.tool === "highlighter") {
    ctx.globalAlpha = isDark ? 0.3 : 0.28;
  }

  const p0 = item.points[0];
  const pLast = item.points[item.points.length - 1];

  if (item.tool === "pen" || item.tool === "highlighter") {
    ctx.beginPath();
    ctx.moveTo(p0.x, p0.y);
    if (item.points.length === 1) {
      ctx.arc(p0.x, p0.y, Math.max(1, ctx.lineWidth / 2), 0, Math.PI * 2);
      ctx.fill();
    } else {
      for (let i = 1; i < item.points.length - 1; i++) {
        const midX = (item.points[i].x + item.points[i + 1].x) / 2;
        const midY = (item.points[i].y + item.points[i + 1].y) / 2;
        ctx.quadraticCurveTo(item.points[i].x, item.points[i].y, midX, midY);
      }
      ctx.lineTo(pLast.x, pLast.y);
      ctx.stroke();
    }
  } else if (item.tool === "line") {
    ctx.beginPath();
    ctx.moveTo(p0.x, p0.y);
    ctx.lineTo(pLast.x, pLast.y);
    ctx.stroke();
  } else if (item.tool === "arrow") {
    ctx.beginPath();
    ctx.moveTo(p0.x, p0.y);
    ctx.lineTo(pLast.x, pLast.y);
    ctx.stroke();

    const angle = Math.atan2(pLast.y - p0.y, pLast.x - p0.x);
    const headLen = Math.max(10, item.width * 3.4);
    ctx.beginPath();
    ctx.moveTo(pLast.x, pLast.y);
    ctx.lineTo(
      pLast.x - headLen * Math.cos(angle - Math.PI / 6),
      pLast.y - headLen * Math.sin(angle - Math.PI / 6)
    );
    ctx.lineTo(
      pLast.x - headLen * Math.cos(angle + Math.PI / 6),
      pLast.y - headLen * Math.sin(angle + Math.PI / 6)
    );
    ctx.closePath();
    ctx.fill();
  } else if (item.tool === "rect") {
    ctx.strokeRect(p0.x, p0.y, pLast.x - p0.x, pLast.y - p0.y);
  } else if (item.tool === "ellipse") {
    const cx = (p0.x + pLast.x) / 2;
    const cy = (p0.y + pLast.y) / 2;
    const rx = Math.abs(pLast.x - p0.x) / 2;
    const ry = Math.abs(pLast.y - p0.y) / 2;
    ctx.beginPath();
    ctx.ellipse(cx, cy, Math.max(1, rx), Math.max(1, ry), 0, 0, Math.PI * 2);
    ctx.stroke();
  } else if (item.tool === "text" && item.text) {
    const fontSize = Math.max(13, item.width * 4 + 6);
    ctx.font = `600 ${fontSize}px Inter, -apple-system, BlinkMacSystemFont, sans-serif`;
    ctx.textBaseline = "top";
    const lines = item.text.split("\n");
    lines.forEach((line, idx) => {
      ctx.fillText(line, p0.x, p0.y + idx * (fontSize + 4));
    });
  }

  ctx.restore();
}

function pointNearItem(
  pt: { x: number; y: number },
  item: WhiteboardItem,
  radius = 14
): boolean {
  if (item.points.length === 0) return false;
  if (item.tool === "rect" || item.tool === "ellipse") {
    const p0 = item.points[0];
    const p1 = item.points[item.points.length - 1];
    const minX = Math.min(p0.x, p1.x) - radius;
    const maxX = Math.max(p0.x, p1.x) + radius;
    const minY = Math.min(p0.y, p1.y) - radius;
    const maxY = Math.max(p0.y, p1.y) + radius;
    return pt.x >= minX && pt.x <= maxX && pt.y >= minY && pt.y <= maxY;
  }
  if (item.tool === "text") {
    const p0 = item.points[0];
    const w = Math.max(40, (item.text?.length ?? 4) * 9);
    return pt.x >= p0.x - 8 && pt.x <= p0.x + w && pt.y >= p0.y - 8 && pt.y <= p0.y + 28;
  }
  if (item.tool === "line" || item.tool === "arrow") {
    const a = item.points[0];
    const b = item.points[item.points.length - 1];
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const len2 = dx * dx + dy * dy;
    if (len2 === 0) return Math.hypot(pt.x - a.x, pt.y - a.y) <= radius;
    const t = Math.max(0, Math.min(1, ((pt.x - a.x) * dx + (pt.y - a.y) * dy) / len2));
    const projX = a.x + t * dx;
    const projY = a.y + t * dy;
    return Math.hypot(pt.x - projX, pt.y - projY) <= radius;
  }
  for (const p of item.points) {
    if (Math.hypot(pt.x - p.x, pt.y - p.y) <= radius + item.width) return true;
  }
  return false;
}

export function FreehandCanvas({
  value,
  onChange,
  theme,
  onHide,
}: FreehandCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const [tool, setTool] = useState<WhiteboardTool>("pen");
  const [colorId, setColorId] = useState<string>("ink");
  const [strokeWidth, setStrokeWidth] = useState<number>(2);
  const [showGrid, setShowGrid] = useState(true);
  const [expanded, setExpanded] = useState(false);

  const [draftItem, setDraftItem] = useState<WhiteboardItem | null>(null);
  const [textInput, setTextInput] = useState<{
    x: number;
    y: number;
    value: string;
  } | null>(null);
  const [undoStack, setUndoStack] = useState<WhiteboardItem[][]>([]);
  const [redoStack, setRedoStack] = useState<WhiteboardItem[][]>([]);
  const [canvasSize, setCanvasSize] = useState({ width: 720, height: 340 });

  const drawingRef = useRef(false);
  const erasingRef = useRef(false);
  const erasedAnyRef = useRef(false);

  const resolvedSwatchColor = (() => {
    if (colorId === "ink") return "ink";
    const found = SWATCHES.find((s) => s.id === colorId);
    return found ? (theme !== "light" ? found.dark : found.light) : "ink";
  })();

  const pushHistory = useCallback((snapshot: WhiteboardItem[]) => {
    setUndoStack((prev) => [...prev.slice(-39), snapshot]);
    setRedoStack([]);
  }, []);

  // Observe container width/height cleanly
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (!rect) return;
      const w = Math.max(300, Math.floor(rect.width));
      const h = Math.max(220, Math.floor(rect.height));
      setCanvasSize((prev) => (prev.width === w && prev.height === h ? prev : { width: w, height: h }));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [expanded]);

  // Redraw canvas whenever items, draft, theme, grid, or size changes
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(canvasSize.width * dpr);
    canvas.height = Math.floor(canvasSize.height * dpr);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, canvasSize.width, canvasSize.height);

    // Background fill
    ctx.fillStyle = theme === "oled" ? "#000000" : theme === "dark" ? "#1b1b1e" : "#f8fafc";
    ctx.fillRect(0, 0, canvasSize.width, canvasSize.height);

    // Optional dotted grid
    if (showGrid) {
      ctx.fillStyle = theme !== "light" ? "rgba(255,255,255,0.09)" : "rgba(0,0,0,0.09)";
      const gap = 20;
      for (let x = gap; x < canvasSize.width; x += gap) {
        for (let y = gap; y < canvasSize.height; y += gap) {
          ctx.fillRect(x, y, 1.5, 1.5);
        }
      }
    }

    for (const item of value.items) {
      drawItem(ctx, item, theme);
    }
    if (draftItem) {
      drawItem(ctx, draftItem, theme);
    }
  }, [value.items, draftItem, theme, showGrid, canvasSize]);

  const getPoint = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    return {
      x: Math.round((e.clientX - rect.left) * 10) / 10,
      y: Math.round((e.clientY - rect.top) * 10) / 10,
    };
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (e.button !== 0) return;
    const pt = getPoint(e);

    if (tool === "text") {
      setTextInput({ x: pt.x, y: pt.y, value: "" });
      return;
    }

    e.currentTarget.setPointerCapture(e.pointerId);

    if (tool === "eraser") {
      erasingRef.current = true;
      erasedAnyRef.current = false;
      const remaining = value.items.filter((it) => !pointNearItem(pt, it));
      if (remaining.length !== value.items.length) {
        pushHistory(value.items);
        erasedAnyRef.current = true;
        onChange({ items: remaining });
      }
      return;
    }

    drawingRef.current = true;
    setDraftItem({
      id: `wb-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      tool,
      color: resolvedSwatchColor,
      width: strokeWidth,
      points: [pt],
    });
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const pt = getPoint(e);

    if (erasingRef.current && tool === "eraser") {
      const remaining = value.items.filter((it) => !pointNearItem(pt, it));
      if (remaining.length !== value.items.length) {
        if (!erasedAnyRef.current) {
          pushHistory(value.items);
          erasedAnyRef.current = true;
        }
        onChange({ items: remaining });
      }
      return;
    }

    if (!drawingRef.current || !draftItem) return;
    if (draftItem.tool === "pen" || draftItem.tool === "highlighter") {
      const last = draftItem.points[draftItem.points.length - 1];
      if (last && Math.hypot(pt.x - last.x, pt.y - last.y) < 2) return;
      setDraftItem({ ...draftItem, points: [...draftItem.points, pt] });
    } else {
      setDraftItem({ ...draftItem, points: [draftItem.points[0], pt] });
    }
  };

  const handlePointerUp = () => {
    erasingRef.current = false;
    erasedAnyRef.current = false;
    if (!drawingRef.current || !draftItem) return;
    drawingRef.current = false;
    pushHistory(value.items);
    onChange({ items: [...value.items, draftItem] });
    setDraftItem(null);
  };

  const commitText = () => {
    if (!textInput) return;
    const trimmed = textInput.value.trim();
    if (trimmed) {
      pushHistory(value.items);
      onChange({
        items: [
          ...value.items,
          {
            id: `wb-txt-${Date.now()}`,
            tool: "text",
            color: resolvedSwatchColor,
            width: strokeWidth,
            points: [{ x: textInput.x, y: textInput.y }],
            text: trimmed,
          },
        ],
      });
    }
    setTextInput(null);
  };

  const handleUndo = () => {
    if (undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setRedoStack((r) => [...r, value.items]);
    onChange({ items: prev });
  };

  const handleRedo = () => {
    if (redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((u) => [...u, value.items]);
    onChange({ items: next });
  };

  const handleClear = () => {
    if (value.items.length === 0) return;
    pushHistory(value.items);
    onChange({ items: [] });
  };

  const handleExportPng = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const link = document.createElement("a");
    link.download = "4son-whiteboard.png";
    link.href = canvas.toDataURL("image/png");
    link.click();
  };

  const tools: { id: WhiteboardTool; label: string; icon: typeof Pen }[] = [
    { id: "pen", label: "Pen", icon: Pen },
    { id: "highlighter", label: "Highlight", icon: Highlighter },
    { id: "line", label: "Line", icon: Minus },
    { id: "arrow", label: "Arrow", icon: ArrowUpRight },
    { id: "rect", label: "Box", icon: Square },
    { id: "ellipse", label: "Circle", icon: Circle },
    { id: "text", label: "Text", icon: Type },
    { id: "eraser", label: "Eraser", icon: Eraser },
  ];

  const boardBody = (
    <div
      className={`flex flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] ${
        expanded ? "h-[86vh] w-[92vw] max-w-6xl shadow-2xl" : "h-full"
      }`}
    >
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1.5">
        <div className="flex flex-wrap items-center gap-1">
          <span className="mr-1 text-[11px] font-bold text-[#ffa116]">
            Whiteboard
          </span>
          {tools.map((t) => {
            const Icon = t.icon;
            const active = tool === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTool(t.id)}
                title={t.label}
                aria-label={t.label}
                className={`flex cursor-pointer items-center gap-1 rounded-md px-1.5 py-1 text-[11px] font-medium transition-colors ${
                  active
                    ? "bg-[#ffa116]/20 text-[var(--accent-text)] ring-1 ring-[#ffa116]/50"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
              </button>
            );
          })}

          <div className="mx-1 h-4 w-px bg-[var(--border-default)]" />

          {/* Color Swatches */}
          <div className="flex items-center gap-1">
            {SWATCHES.map((s) => {
              const hex = theme !== "light" ? s.dark : s.light;
              const selected = colorId === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setColorId(s.id)}
                  title={s.label}
                  aria-label={`Color ${s.label}`}
                  className={`h-4 w-4 cursor-pointer rounded-full border transition-transform ${
                    selected
                      ? "scale-115 border-[var(--text-primary)] ring-2 ring-[#ffa116]/60"
                      : "border-[var(--border-strong)] hover:scale-110"
                  }`}
                  style={{ backgroundColor: hex }}
                />
              );
            })}
          </div>

          <div className="mx-1 h-4 w-px bg-[var(--border-default)]" />

          {/* Stroke Width */}
          <div className="flex items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] p-0.5">
            {WIDTHS.map((w) => (
              <button
                key={w.label}
                type="button"
                onClick={() => setStrokeWidth(w.value)}
                className={`cursor-pointer rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                  strokeWidth === w.value
                    ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                {w.label}
              </button>
            ))}
          </div>
        </div>

        {/* Right Actions */}
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setShowGrid((g) => !g)}
            title="Toggle dot grid"
            className={`cursor-pointer rounded p-1 transition-colors ${
              showGrid
                ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Grid className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleUndo}
            disabled={undoStack.length === 0}
            title="Undo"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:opacity-35"
          >
            <Undo2 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleRedo}
            disabled={redoStack.length === 0}
            title="Redo"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:opacity-35"
          >
            <Redo2 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleExportPng}
            title="Export PNG"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <Download className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleClear}
            disabled={value.items.length === 0}
            title="Clear whiteboard"
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--hard)]/15 hover:text-[var(--hard)] disabled:opacity-35"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            title={expanded ? "Exit fullscreen" : "Expand whiteboard"}
            className="cursor-pointer rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            {expanded ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
          {onHide && !expanded && (
            <button
              type="button"
              onClick={onHide}
              className="ml-1 cursor-pointer rounded px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              Hide
            </button>
          )}
        </div>
      </div>

      {/* Interactive Canvas Surface */}
      <div
        ref={containerRef}
        className="relative min-h-[240px] flex-1 overflow-hidden select-none"
      >
        <canvas
          ref={canvasRef}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
          style={{ width: canvasSize.width, height: canvasSize.height }}
          className={`block touch-none ${
            tool === "eraser"
              ? "cursor-cell"
              : tool === "text"
              ? "cursor-text"
              : "cursor-crosshair"
          }`}
        />

        {value.items.length === 0 && !draftItem && !textInput && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <span className="rounded-lg border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)]/80 px-3 py-1.5 text-[11px] text-[var(--text-muted)]">
              Freehand sketch pad — draw flows, capacity math, or quick diagrams
            </span>
          </div>
        )}

        {textInput && (
          <input
            autoFocus
            type="text"
            value={textInput.value}
            onChange={(e) => setTextInput({ ...textInput, value: e.target.value })}
            onBlur={commitText}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                commitText();
              } else if (e.key === "Escape") {
                setTextInput(null);
              }
            }}
            placeholder="Type label & Enter..."
            style={{ left: textInput.x, top: textInput.y }}
            className="absolute z-10 min-w-[140px] rounded border border-[#ffa116] bg-[var(--bg-surface)] px-2 py-0.5 text-xs font-semibold text-[var(--text-primary)] shadow-md focus:outline-none"
          />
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
        aria-label="Expanded Free Whiteboard"
        onClick={() => setExpanded(false)}
      >
        <div onClick={(e) => e.stopPropagation()}>{boardBody}</div>
      </div>
    );
  }

  return boardBody;
}

import { memo, useEffect, useId, useState } from "react";
import mermaid from "mermaid";
import { Code2, Maximize2, X } from "lucide-react";
import type { Theme } from "../context/AppContext";

interface MermaidDiagramProps {
  chart: string;
  theme: Theme;
  title?: string;
  compact?: boolean;
}

let lastInitTheme: Theme | null = null;

function ensureMermaidInit(theme: Theme) {
  if (lastInitTheme === theme) return;
  lastInitTheme = theme;
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: "strict",
    theme: theme === "light" ? "default" : "dark",
    fontFamily:
      'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    flowchart: {
      curve: "basis",
      padding: 12,
    },
    sequence: {
      actorMargin: 36,
      boxMargin: 8,
      messageMargin: 28,
      mirrorActors: false,
    },
    themeVariables:
      theme === "oled"
        ? {
            background: "#000000",
            primaryColor: "#181326",
            primaryTextColor: "#f4f4f6",
            primaryBorderColor: "#a855f7",
            lineColor: "#71717a",
            secondaryColor: "#0e1720",
            tertiaryColor: "#0b0b0d",
            noteBkgColor: "#1e180c",
            noteTextColor: "#fde68a",
            noteBorderColor: "#ffa116",
            actorBkg: "#0b0b0d",
            actorBorder: "#a855f7",
            actorTextColor: "#f4f4f6",
            signalColor: "#a1a1aa",
            signalTextColor: "#f4f4f6",
          }
        : theme === "dark"
        ? {
            background: "#1f1f1f",
            primaryColor: "#2d2640",
            primaryTextColor: "#eff1f6",
            primaryBorderColor: "#a855f7",
            lineColor: "#8b92a5",
            secondaryColor: "#222b36",
            tertiaryColor: "#282828",
            noteBkgColor: "#302a1d",
            noteTextColor: "#fde68a",
            noteBorderColor: "#ffa116",
            actorBkg: "#282828",
            actorBorder: "#a855f7",
            actorTextColor: "#eff1f6",
            signalColor: "#a1a1aa",
            signalTextColor: "#eff1f6",
          }
        : {
            background: "#ffffff",
            primaryColor: "#f3e8ff",
            primaryTextColor: "#1a1a1a",
            primaryBorderColor: "#9333ea",
            lineColor: "#64748b",
            secondaryColor: "#e0f2fe",
            tertiaryColor: "#f8fafc",
            noteBkgColor: "#fef3c7",
            noteTextColor: "#78350f",
            noteBorderColor: "#f59e0b",
          },
  });
}

export const MermaidDiagram = memo(function MermaidDiagram({
  chart,
  theme,
  title,
  compact = false,
}: MermaidDiagramProps) {
  const reactId = useId().replace(/[^a-zA-Z0-9]/g, "");
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [showSource, setShowSource] = useState(false);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    const trimmed = chart.trim();
    if (!trimmed) {
      setSvg("");
      setError(null);
      return;
    }
    let cancelled = false;
    const renderId = `mmd_${reactId}_${Date.now()}`;

    (async () => {
      try {
        ensureMermaidInit(theme);
        const result = await mermaid.render(renderId, trimmed);
        if (!cancelled) {
          setSvg(result.svg);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to render diagram.");
        }
      } finally {
        const orphan = document.getElementById(`d${renderId}`);
        if (orphan) orphan.remove();
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [chart, theme, reactId]);

  if (!chart.trim()) return null;

  return (
    <>
      <div className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)]">
        <div className="flex items-center justify-between border-b border-[var(--border-default)] px-3 py-1.5">
          <span className="text-[11px] font-semibold text-[var(--text-secondary)]">
            {title ?? "Visual Flow"}
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setShowSource((v) => !v)}
              title="Toggle Mermaid source"
              className="flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              <Code2 className="h-3 w-3" />
              <span>{showSource ? "Chart" : "Source"}</span>
            </button>
            {svg && !showSource && (
              <button
                type="button"
                onClick={() => setExpanded(true)}
                title="Expand diagram"
                aria-label="Expand diagram"
                className="flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
              >
                <Maximize2 className="h-3 w-3" />
                <span>Zoom</span>
              </button>
            )}
          </div>
        </div>

        {showSource ? (
          <pre className="max-h-64 overflow-auto bg-[var(--bg-code)] p-3 font-mono text-[11px] text-[var(--text-secondary)]">
            {chart}
          </pre>
        ) : error ? (
          <div className="p-3 text-xs text-[var(--hard)]">
            Diagram render error: {error}
          </div>
        ) : svg ? (
          <div
            className={`mermaid-svg-wrap overflow-x-auto bg-[var(--bg-code)] ${
              compact ? "p-2.5" : "p-3.5"
            }`}
            // Mermaid renders sanitized SVG with securityLevel: 'strict'
            dangerouslySetInnerHTML={{ __html: svg }}
          />
        ) : (
          <div className="py-6 text-center text-xs text-[var(--text-muted)]">
            Rendering visual chart...
          </div>
        )}
      </div>

      {expanded && svg && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-6 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-label={title ?? "Expanded Architecture Diagram"}
          onClick={() => setExpanded(false)}
        >
          <div
            className="flex max-h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-xl border border-[var(--border-strong)] bg-[var(--bg-surface)] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-4 py-2.5">
              <span className="text-xs font-semibold text-[var(--text-primary)]">
                {title ?? "Architecture Visual Chart"}
              </span>
              <button
                type="button"
                onClick={() => setExpanded(false)}
                aria-label="Close diagram preview"
                className="cursor-pointer rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div
              className="mermaid-svg-wrap flex-1 overflow-auto bg-[var(--bg-code)] p-6"
              dangerouslySetInnerHTML={{ __html: svg }}
            />
          </div>
        </div>
      )}
    </>
  );
});

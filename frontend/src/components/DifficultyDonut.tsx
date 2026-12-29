import { memo, useState } from "react";
import type { Difficulty } from "../types/api";

interface DifficultyStats {
  Easy: { solved: number; available: number; target: number };
  Medium: { solved: number; available: number; target: number };
  Hard: { solved: number; available: number; target: number };
  total_solved: number;
  total_available: number;
  total_target: number;
}

const DIFF_CONFIG: {
  key: Difficulty;
  color: string;
  track: string;
  labelClass: string;
}[] = [
  {
    key: "Easy",
    color: "#00b8a3",
    track: "rgba(0, 184, 163, 0.16)",
    labelClass: "text-[var(--easy)]",
  },
  {
    key: "Medium",
    color: "#ffc01e",
    track: "rgba(255, 192, 30, 0.16)",
    labelClass: "text-[var(--medium)]",
  },
  {
    key: "Hard",
    color: "#ff375f",
    track: "rgba(255, 55, 95, 0.16)",
    labelClass: "text-[var(--hard)]",
  },
];

export const DifficultyDonut = memo(function DifficultyDonut({ stats }: { stats: DifficultyStats }) {
  const [hovered, setHovered] = useState<Difficulty | null>(null);

  const size = 164;
  const strokeWidth = 11;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  // Build sequential arcs normalized against the 200-problem total target
  const totalTarget = Math.max(1, stats.total_target);
  let cumulativeFrac = 0;

  const segments = DIFF_CONFIG.map((cfg) => {
    const solved = stats[cfg.key].solved;
    const frac = Math.min(1 - cumulativeFrac, solved / totalTarget);
    const segLength = frac * circumference;
    const offset = -cumulativeFrac * circumference;
    cumulativeFrac += frac;
    return {
      ...cfg,
      solved,
      target: stats[cfg.key].target,
      available: stats[cfg.key].available,
      segLength,
      offset,
    };
  });

  const activeInfo = hovered ? stats[hovered] : null;

  return (
    <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-[var(--text-primary)]">
          Solved Problems
        </h2>
        <span className="font-mono text-xs text-[var(--text-muted)]">
          {stats.total_available} loaded · {stats.total_target} capacity
        </span>
      </div>

      <div className="flex flex-col items-center gap-6 sm:flex-row">
        {/* SVG Radial Ring */}
        <div className="relative flex shrink-0 items-center justify-center">
          <svg
            width={size}
            height={size}
            viewBox={`0 0 ${size} ${size}`}
            className="-rotate-90"
            role="img"
            aria-label={`Solved ${stats.total_solved} of ${stats.total_target} target problems`}
          >
            {/* Base track */}
            <circle
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke="var(--border-default)"
              strokeWidth={strokeWidth}
            />

            {/* Colored solved segments */}
            {segments.map((seg) =>
              seg.segLength > 0 ? (
                <circle
                  key={seg.key}
                  cx={size / 2}
                  cy={size / 2}
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth={hovered === seg.key ? strokeWidth + 2 : strokeWidth}
                  strokeDasharray={`${seg.segLength} ${circumference}`}
                  strokeDashoffset={seg.offset}
                  strokeLinecap="butt"
                  className="transition-all duration-300"
                  opacity={hovered && hovered !== seg.key ? 0.35 : 1}
                />
              ) : null
            )}
          </svg>

          {/* Center Readout */}
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
            {hovered && activeInfo ? (
              <>
                <span className="font-mono text-2xl font-bold text-[var(--text-primary)]">
                  {activeInfo.solved}
                </span>
                <span className="font-mono text-[11px] text-[var(--text-muted)]">
                  / {activeInfo.target}
                </span>
                <span className="mt-0.5 text-[11px] font-semibold text-[var(--text-secondary)]">
                  {hovered}
                </span>
              </>
            ) : (
              <>
                <span className="font-mono text-2xl font-bold text-[var(--text-primary)]">
                  {stats.total_solved}
                </span>
                <span className="font-mono text-[11px] text-[var(--text-muted)]">
                  / {stats.total_target}
                </span>
                <span className="mt-0.5 text-[11px] font-medium text-[var(--text-secondary)]">
                  Solved
                </span>
              </>
            )}
          </div>
        </div>

        {/* Difficulty Breakdown Cards */}
        <div className="w-full flex-1 space-y-2.5">
          {segments.map((seg) => {
            const pct = Math.min(100, (seg.solved / seg.target) * 100);
            return (
              <div
                key={seg.key}
                tabIndex={0}
                onMouseEnter={() => setHovered(seg.key)}
                onMouseLeave={() => setHovered(null)}
                onFocus={() => setHovered(seg.key)}
                onBlur={() => setHovered(null)}
                className="cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3.5 py-2.5 transition-colors hover:border-[var(--border-strong)]"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className={`font-semibold ${seg.labelClass}`}>{seg.key}</span>
                  <div className="font-mono">
                    <span className="font-bold text-[var(--text-primary)]">
                      {seg.solved}
                    </span>
                    <span className="text-[var(--text-muted)]"> / {seg.target}</span>
                  </div>
                </div>
                <div
                  className="mt-2 h-1.5 w-full overflow-hidden rounded-full"
                  style={{ backgroundColor: seg.track }}
                >
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{ width: `${pct}%`, backgroundColor: seg.color }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
});

import { memo, useMemo, useState } from "react";
import type { HeatmapDay } from "../types/api";

const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

const LEVEL_COLORS: Record<number, string> = {
  0: "var(--heat-0)",
  1: "var(--heat-1)",
  2: "var(--heat-2)",
  3: "var(--heat-3)",
  4: "var(--heat-4)",
};

function parseIsoLocal(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function formatReadableDate(iso: string): string {
  const dt = parseIsoLocal(iso);
  return `${MONTHS[dt.getMonth()]} ${dt.getDate()}, ${dt.getFullYear()}`;
}

interface ContributionHeatmapProps {
  days: HeatmapDay[];
  availableYears: number[];
  selectedYear: number | null;
  onSelectYear: (year: number | null) => void;
  windowSubmissions: number;
  windowActiveDays: number;
}

export const ContributionHeatmap = memo(function ContributionHeatmap({
  days,
  availableYears,
  selectedYear,
  onSelectYear,
  windowSubmissions,
  windowActiveDays,
}: ContributionHeatmapProps) {
  const [hovered, setHovered] = useState<HeatmapDay | null>(null);

  const { weeks, monthHeaders } = useMemo(() => {
    if (days.length === 0) {
      return {
        weeks: [] as (HeatmapDay | null)[][],
        monthHeaders: [] as { label: string; colIndex: number }[],
      };
    }

    const firstDate = parseIsoLocal(days[0].date);
    const startPad = firstDate.getDay(); // 0=Sun .. 6=Sat

    const padded: (HeatmapDay | null)[] = [
      ...Array<null>(startPad).fill(null),
      ...days,
    ];
    while (padded.length % 7 !== 0) {
      padded.push(null);
    }

    const cols: (HeatmapDay | null)[][] = [];
    for (let i = 0; i < padded.length; i += 7) {
      cols.push(padded.slice(i, i + 7));
    }

    const headers: { label: string; colIndex: number }[] = [];
    let lastMonth = -1;
    cols.forEach((col, colIdx) => {
      const firstReal = col.find((c): c is HeatmapDay => c !== null);
      if (!firstReal) return;
      const dt = parseIsoLocal(firstReal.date);
      const m = dt.getMonth();
      if (m !== lastMonth) {
        // Avoid squishing two month labels right next to each other
        const prev = headers[headers.length - 1];
        if (!prev || colIdx - prev.colIndex >= 3) {
          headers.push({ label: MONTHS[m], colIndex: colIdx });
        }
        lastMonth = m;
      }
    });

    return { weeks: cols, monthHeaders: headers };
  }, [days]);

  return (
    <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5 sm:p-5">
      {/* Header Row */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">
            <span className="font-mono text-base font-bold">{windowSubmissions}</span>{" "}
            {windowSubmissions === 1 ? "submission" : "submissions"}{" "}
            <span className="font-normal text-[var(--text-secondary)]">
              in {selectedYear ? selectedYear : "the past year"}
            </span>
          </h2>
          <p className="mt-0.5 text-xs text-[var(--text-muted)]">
            Total active days in range:{" "}
            <span className="font-mono font-semibold text-[var(--text-secondary)]">
              {windowActiveDays}
            </span>
          </p>
        </div>

        {/* Year Selector */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => onSelectYear(null)}
            className={`cursor-pointer rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
              selectedYear === null
                ? "border-[#ffa116] bg-[#ffa116]/15 text-[var(--accent-text)]"
                : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
            }`}
          >
            Past 365d
          </button>
          {availableYears.map((yr) => (
            <button
              key={yr}
              type="button"
              onClick={() => onSelectYear(yr)}
              className={`cursor-pointer rounded-lg border px-2.5 py-1 font-mono text-xs font-medium transition-colors ${
                selectedYear === yr
                  ? "border-[#ffa116] bg-[#ffa116]/15 text-[var(--accent-text)]"
                  : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
              }`}
            >
              {yr}
            </button>
          ))}
        </div>
      </div>

      {/* Calendar Grid */}
      <div className="overflow-x-auto pb-1">
        <div className="inline-flex flex-col">
          {/* Month labels aligned to week columns */}
          <div className="relative mb-1.5 ml-8 h-4" style={{ width: `${weeks.length * 14}px` }}>
            {monthHeaders.map((mh) => (
              <span
                key={`${mh.label}-${mh.colIndex}`}
                className="absolute text-[10px] font-medium text-[var(--text-muted)]"
                style={{ left: `${mh.colIndex * 14}px` }}
              >
                {mh.label}
              </span>
            ))}
          </div>

          <div className="flex items-start gap-1.5">
            {/* Weekday labels (Sun - Sat) */}
            <div className="grid grid-rows-7 gap-[3px] pr-1 text-right text-[10px] leading-[11px] text-[var(--text-muted)]">
              {WEEKDAYS.map((wd, i) => (
                <span key={wd} className="h-[11px] w-6">
                  {i === 0 || i === 1 || i === 3 || i === 5 ? wd : ""}
                </span>
              ))}
            </div>

            {/* 52-53 Week Columns */}
            <div
              className="flex gap-[3px]"
              role="grid"
              aria-label="Daily coding activity heatmap"
            >
              {weeks.map((col, colIdx) => (
                <div key={colIdx} className="grid grid-rows-7 gap-[3px]" role="row">
                  {col.map((cell, rowIdx) => {
                    if (!cell) {
                      return <span key={rowIdx} className="h-[11px] w-[11px]" />;
                    }
                    const desc = `${formatReadableDate(cell.date)}: ${cell.submissions_count} submissions, ${cell.unique_solved_count} solved`;
                    return (
                      <button
                        key={cell.date}
                        type="button"
                        aria-label={desc}
                        onMouseEnter={() => setHovered(cell)}
                        onMouseLeave={() => setHovered((cur) => (cur?.date === cell.date ? null : cur))}
                        onFocus={() => setHovered(cell)}
                        onBlur={() => setHovered((cur) => (cur?.date === cell.date ? null : cur))}
                        className="h-[11px] w-[11px] cursor-pointer rounded-[2px] border border-black/10 transition-transform hover:scale-125 focus-visible:scale-125 dark:border-white/5"
                        style={{ backgroundColor: LEVEL_COLORS[cell.level] }}
                      />
                    );
                  })}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Footer: Live Tooltip Bar + Intensity Legend */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-default)] pt-3 text-xs">
        <div className="min-h-[18px] text-[var(--text-secondary)]">
          {hovered ? (
            <span>
              <strong className="font-semibold text-[var(--text-primary)]">
                {formatReadableDate(hovered.date)}
              </strong>{" "}
              —{" "}
              <span className="font-mono text-[var(--text-primary)]">
                {hovered.submissions_count}
              </span>{" "}
              {hovered.submissions_count === 1 ? "submission" : "submissions"},{" "}
              <span className="font-mono text-[var(--accept)]">
                {hovered.accepted_count}
              </span>{" "}
              accepted,{" "}
              <span className="font-mono text-[#ffa116]">
                {hovered.unique_solved_count}
              </span>{" "}
              unique solved
            </span>
          ) : (
            <span className="text-[var(--text-muted)]">
              Hover or focus any day cell to inspect exact submission details.
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
          <span>Less</span>
          {[0, 1, 2, 3, 4].map((lvl) => (
            <span
              key={lvl}
              className="h-[11px] w-[11px] rounded-[2px] border border-black/10 dark:border-white/5"
              style={{ backgroundColor: LEVEL_COLORS[lvl] }}
            />
          ))}
          <span>More</span>
        </div>
      </div>
    </div>
  );
});

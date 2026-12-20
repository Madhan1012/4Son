import type {
  Difficulty,
  Language,
  ShellGradeMode,
  ShellVerdict,
  SourcePlatform,
  SqlSourcePlatform,
  Verdict,
} from "../types/api";
import { LANGUAGE_META } from "../lib/api";

export function DifficultyBadge({
  difficulty,
  compact = false,
}: {
  difficulty: Difficulty;
  compact?: boolean;
}) {
  const styles: Record<Difficulty, string> = {
    Easy: "text-[var(--easy)] bg-[#00b8a3]/12 border-[#00b8a3]/25",
    Medium: "text-[var(--medium)] bg-[#ffc01e]/12 border-[#ffc01e]/25",
    Hard: "text-[var(--hard)] bg-[#ff375f]/12 border-[#ff375f]/25",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border font-medium whitespace-nowrap ${
        compact ? "px-2 py-0.5 text-xs" : "px-2.5 py-0.5 text-xs"
      } ${styles[difficulty]}`}
    >
      {difficulty}
    </span>
  );
}

export function SourceBadge({
  source,
}: {
  source: SourcePlatform | SqlSourcePlatform;
}) {
  const styles: Record<string, string> = {
    LeetCode: "text-[#ffa116] bg-[#ffa116]/12 border-[#ffa116]/25",
    HackerRank: "text-[#00b8a3] bg-[#00b8a3]/12 border-[#00b8a3]/25",
    CodeChef: "text-[#a78bfa] bg-[#a78bfa]/12 border-[#a78bfa]/25",
    StrataScratch: "text-[#38bdf8] bg-[#38bdf8]/12 border-[#38bdf8]/25",
    DataLemur: "text-[#34d399] bg-[#34d399]/12 border-[#34d399]/25",
    "8 Week SQL Challenge": "text-[#f472b6] bg-[#f472b6]/12 border-[#f472b6]/25",
    LinuxLab: "text-[#22c55e] bg-[#22c55e]/12 border-[#22c55e]/25",
    GitLab: "text-[#f97316] bg-[#f97316]/12 border-[#f97316]/25",
    "4Son Original": "text-[#c084fc] bg-[#a855f7]/12 border-[#a855f7]/25",
    Custom:
      "text-[var(--text-secondary)] bg-[var(--bg-surface-elevated)] border-[var(--border-strong)]",
  };
  const cls =
    styles[source] ??
    "text-[var(--text-secondary)] bg-[var(--bg-surface-elevated)] border-[var(--border-strong)]";
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap ${cls}`}
    >
      {source}
    </span>
  );
}

export function LangMiniBadge({ language }: { language: Language }) {
  const meta = LANGUAGE_META[language];
  const colorMap: Record<Language, string> = {
    python: "text-blue-400 bg-blue-500/15 border-blue-500/30",
    c: "text-purple-400 bg-purple-500/15 border-purple-500/30",
    rust: "text-orange-400 bg-orange-500/15 border-orange-500/30",
    java: "text-red-400 bg-red-500/15 border-red-500/30",
  };
  return (
    <span
      title={`Solved in ${meta.label}`}
      className={`inline-flex items-center justify-center rounded border px-1.5 py-0.5 text-[10px] font-semibold font-mono leading-none ${colorMap[language]}`}
    >
      {meta.short}
    </span>
  );
}

export function VerdictText({ verdict }: { verdict: Verdict | ShellVerdict }) {
  const color =
    verdict === "Accepted"
      ? "text-[var(--accept)]"
      : verdict === "Time Limit Exceeded" || verdict === "Constraint Violation"
      ? "text-[var(--medium)]"
      : "text-[var(--hard)]";
  return <span className={`font-semibold ${color}`}>{verdict}</span>;
}

export function GradeModeBadge({ mode }: { mode: ShellGradeMode }) {
  const styles: Record<ShellGradeMode, string> = {
    stdout: "border-[#38bdf8]/30 bg-[#38bdf8]/10 text-[#38bdf8]",
    workspace: "border-[#22c55e]/30 bg-[#22c55e]/10 text-[#22c55e]",
    both: "border-[#a855f7]/30 bg-[#a855f7]/10 text-[#c084fc]",
  };
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${styles[mode]}`}
    >
      {mode}
    </span>
  );
}

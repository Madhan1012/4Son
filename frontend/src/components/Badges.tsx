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
    Easy: "text-[var(--easy)] bg-[var(--easy-bg)] border-[#0f766e]/25 dark:border-[#00b8a3]/25",
    Medium: "text-[var(--medium)] bg-[var(--medium-bg)] border-[#b45309]/25 dark:border-[#ffc01e]/25",
    Hard: "text-[var(--hard)] bg-[var(--hard-bg)] border-[#be123c]/25 dark:border-[#ff375f]/25",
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
    LeetCode: "text-[#1e40af] bg-[#dbeafe] border-[#2563eb]/25 dark:text-[#ffa116] dark:bg-[#ffa116]/12 dark:border-[#ffa116]/25",
    HackerRank: "text-[#0f766e] bg-[#ccfbf1] border-[#0f766e]/25 dark:text-[#00b8a3] dark:bg-[#00b8a3]/12 dark:border-[#00b8a3]/25",
    CodeChef: "text-[#6d28d9] bg-[#ede9fe] border-[#7c3aed]/25 dark:text-[#a78bfa] dark:bg-[#a78bfa]/12 dark:border-[#a78bfa]/25",
    StrataScratch: "text-[#0369a1] bg-[#e0f2fe] border-[#0284c7]/25 dark:text-[#38bdf8] dark:bg-[#38bdf8]/12 dark:border-[#38bdf8]/25",
    DataLemur: "text-[#047857] bg-[#d1fae5] border-[#059669]/25 dark:text-[#34d399] dark:bg-[#34d399]/12 dark:border-[#34d399]/25",
    "8 Week SQL Challenge": "text-[#be123c] bg-[#ffe4e6] border-[#be123c]/25 dark:text-[#f472b6] dark:bg-[#f472b6]/12 dark:border-[#f472b6]/25",
    LinuxLab: "text-[#047857] bg-[#d1fae5] border-[#059669]/25 dark:text-[#22c55e] dark:bg-[#22c55e]/12 dark:border-[#22c55e]/25",
    GitLab: "text-[#b45309] bg-[#fef3c7] border-[#d97706]/25 dark:text-[#f97316] dark:bg-[#f97316]/12 dark:border-[#f97316]/25",
    "4Son Original": "text-[#6d28d9] bg-[#ede9fe] border-[#7c3aed]/25 dark:text-[#c084fc] dark:bg-[#a855f7]/12 dark:border-[#a855f7]/25",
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
    python: "text-blue-700 bg-blue-100 border-blue-600/25 dark:text-blue-400 dark:bg-blue-500/15 dark:border-blue-500/30",
    c: "text-purple-700 bg-purple-100 border-purple-600/25 dark:text-purple-400 dark:bg-purple-500/15 dark:border-purple-500/30",
    rust: "text-amber-700 bg-amber-100 border-amber-600/25 dark:text-orange-400 dark:bg-orange-500/15 dark:border-orange-500/30",
    java: "text-rose-700 bg-rose-100 border-rose-600/25 dark:text-red-400 dark:bg-red-500/15 dark:border-red-500/30",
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
    stdout: "border-[#0284c7]/25 bg-[#e0f2fe] text-[#0369a1] dark:border-[#38bdf8]/30 dark:bg-[#38bdf8]/10 dark:text-[#38bdf8]",
    workspace: "border-[#059669]/25 bg-[#d1fae5] text-[#047857] dark:border-[#22c55e]/30 dark:bg-[#22c55e]/10 dark:text-[#22c55e]",
    both: "border-[#7c3aed]/25 bg-[#ede9fe] text-[#6d28d9] dark:border-[#a855f7]/30 dark:bg-[#a855f7]/10 dark:text-[#c084fc]",
  };
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${styles[mode]}`}
    >
      {mode}
    </span>
  );
}

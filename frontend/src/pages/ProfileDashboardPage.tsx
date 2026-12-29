import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Award,
  Brain,
  CalendarDays,
  Clock,
  Code2,
  Database,
  Flame,
  GitBranch,
  Loader2,
  Network,
  Target,
  Terminal,
  Timer,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api, LANGUAGE_META } from "../lib/api";
import type {
  Language,
  ProfileStats,
  SdAttempt,
  ShellSubmission,
  SqlSubmission,
  Submission,
} from "../types/api";
import { DifficultyBadge, VerdictText } from "../components/Badges";
import { ContributionHeatmap } from "../components/ContributionHeatmap";
import { DifficultyDonut } from "../components/DifficultyDonut";
import { SubmissionModal } from "../components/SubmissionModal";

const LANGUAGES: Language[] = ["python", "c", "rust", "java"];

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return name.slice(0, 2).toUpperCase();
}

export function ProfileDashboardPage() {
  const { activeProfile, updateActiveProfile } = useApp();

  const [stats, setStats] = useState<ProfileStats | null>(null);
  const [recentSubs, setRecentSubs] = useState<Submission[]>([]);
  const [recentSqlSubs, setRecentSqlSubs] = useState<SqlSubmission[]>([]);
  const [recentBashSubs, setRecentBashSubs] = useState<ShellSubmission[]>([]);
  const [recentGitSubs, setRecentGitSubs] = useState<ShellSubmission[]>([]);
  const [recentSdAttempts, setRecentSdAttempts] = useState<SdAttempt[]>([]);
  const [subTab, setSubTab] = useState<"dsa" | "sql" | "bash" | "git" | "sd">("dsa");
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [inspectSub, setInspectSub] = useState<Submission | null>(null);

  useEffect(() => {
    if (!activeProfile) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    (async () => {
      try {
        const [st, subs, sqlSubs, bashSubs, gitSubs, sdAtts] = await Promise.all([
          api.getProfileStats(activeProfile.id, selectedYear),
          api.getSubmissions({ profile_id: activeProfile.id, limit: 25 }),
          api.getSqlSubmissions({ profile_id: activeProfile.id, limit: 25 }),
          api.getShellSubmissions({ profile_id: activeProfile.id, track: "bash", limit: 25 }),
          api.getShellSubmissions({ profile_id: activeProfile.id, track: "git", limit: 25 }),
          api.getSdAttempts({ profile_id: activeProfile.id, limit: 25 }),
        ]);
        if (!cancelled) {
          setStats(st);
          setRecentSubs(subs);
          setRecentSqlSubs(sqlSubs);
          setRecentBashSubs(bashSubs);
          setRecentGitSubs(gitSubs);
          setRecentSdAttempts(sdAtts);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load profile stats.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [activeProfile?.id, selectedYear]);

  if (loading && !stats) {
    return (
      <div className="flex h-[60vh] items-center justify-center gap-2 text-xs text-[var(--text-muted)]">
        <Loader2 className="h-4 w-4 animate-spin text-[#ffa116]" />
        <span>Loading local tracker dashboard...</span>
      </div>
    );
  }

  if (error || !stats) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 text-center text-sm text-[var(--hard)]">
        {error ?? "Could not load profile statistics."}
      </div>
    );
  }

  const acceptRate =
    stats.activity.total_submissions > 0
      ? Math.round((stats.activity.total_accepted / stats.activity.total_submissions) * 100)
      : 0;
  const maxLangSolved = Math.max(
    1,
    ...LANGUAGES.map((l) => stats.languages[l] ?? 0)
  );

  return (
    <main className="mx-auto max-w-[1380px] space-y-4 px-3 py-4 sm:space-y-5 sm:px-4 sm:py-6">
      {/* Profile Identity Header */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 sm:p-5">
        <div className="flex items-center gap-4">
          <div
            className="flex h-14 w-14 items-center justify-center rounded-2xl text-lg font-bold text-[#1a1a1a] shadow-sm"
            style={{ backgroundColor: stats.profile.avatar_color }}
          >
            {initials(stats.profile.display_name)}
          </div>
          <div>
            <h1 className="text-lg font-bold text-[var(--text-primary)]">
              {stats.profile.display_name}
            </h1>
            <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-[var(--text-muted)]">
              <span className="font-mono">@{stats.profile.username}</span>
              <span>·</span>
              <span>Local SQLite Profile</span>
              {stats.profile.last_solved_date && (
                <>
                  <span>·</span>
                  <span>Last solved: {stats.profile.last_solved_date}</span>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <label
            htmlFor="pref-lang-select"
            className="text-xs font-medium text-[var(--text-secondary)]"
          >
            Preferred Language:
          </label>
          <select
            id="pref-lang-select"
            value={activeProfile?.preferred_lang ?? stats.profile.preferred_lang}
            onChange={(e) =>
              void updateActiveProfile({ preferred_lang: e.target.value as Language })
            }
            className="cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
          >
            {LANGUAGES.map((lang) => (
              <option key={lang} value={lang}>
                {LANGUAGE_META[lang].label}
              </option>
            ))}
          </select>
        </div>
      </section>

      {/* Study Studio Shortcuts */}
      <section className="grid gap-2.5 sm:grid-cols-3">
        <Link
          to="/study?tab=review"
          className="flex items-center gap-3 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] px-4 py-3 transition-colors hover:border-[#14b8a6]/50 hover:bg-[var(--bg-surface-hover)]"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#14b8a6]/15 text-[#14b8a6]">
            <Brain className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-[var(--text-primary)]">
              Spaced Repetition Queue
            </div>
            <div className="truncate text-[11px] text-[var(--text-muted)]">
              Review problems scheduled from history
            </div>
          </div>
        </Link>

        <Link
          to="/study?tab=mock"
          className="flex items-center gap-3 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] px-4 py-3 transition-colors hover:border-[#ffa116]/50 hover:bg-[var(--bg-surface-hover)]"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#ffa116]/15 text-[#ffa116]">
            <Timer className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-[var(--text-primary)]">
              Timed DSA + SQL Mock
            </div>
            <div className="truncate text-[11px] text-[var(--text-muted)]">
              Mixed timed test with result summary
            </div>
          </div>
        </Link>

        <Link
          to="/study?tab=weak"
          className="flex items-center gap-3 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] px-4 py-3 transition-colors hover:border-[var(--hard)]/50 hover:bg-[var(--bg-surface-hover)]"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--hard)]/15 text-[var(--hard)]">
            <Target className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-[var(--text-primary)]">
              Weak Topics View
            </div>
            <div className="truncate text-[11px] text-[var(--text-muted)]">
              Target low-accuracy &amp; rusty topics
            </div>
          </div>
        </Link>
      </section>

      {/* Streak & Activity Summary Cards */}
      <section className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Current Streak</span>
            <Flame
              className={`h-4 w-4 ${
                stats.activity.solved_today
                  ? "fill-[#ffa116] text-[#ffa116]"
                  : "text-[var(--text-muted)]"
              }`}
            />
          </div>
          <div className="mt-2 flex items-baseline gap-1.5 font-mono">
            <span className="text-2xl font-bold text-[var(--text-primary)]">
              {stats.activity.current_streak}
            </span>
            <span className="text-xs text-[var(--text-muted)]">
              {stats.activity.current_streak === 1 ? "day" : "days"}
            </span>
          </div>
          <p className="mt-1 text-[11px] text-[var(--text-muted)]">
            {stats.activity.solved_today ? (
              <span className="text-[#ffa116]">Solved today — streak active!</span>
            ) : (
              "Solve 1 problem today to extend"
            )}
          </p>
        </div>

        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Longest Streak</span>
            <Award className="h-4 w-4 text-[#ffc01e]" />
          </div>
          <div className="mt-2 flex items-baseline gap-1.5 font-mono">
            <span className="text-2xl font-bold text-[var(--text-primary)]">
              {stats.activity.longest_streak}
            </span>
            <span className="text-xs text-[var(--text-muted)]">
              {stats.activity.longest_streak === 1 ? "day" : "days"}
            </span>
          </div>
          <p className="mt-1 text-[11px] text-[var(--text-muted)]">
            All-time personal record
          </p>
        </div>

        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Total Active Days</span>
            <CalendarDays className="h-4 w-4 text-[var(--easy)]" />
          </div>
          <div className="mt-2 flex items-baseline gap-1.5 font-mono">
            <span className="text-2xl font-bold text-[var(--text-primary)]">
              {stats.activity.total_active_days}
            </span>
            <span className="text-xs text-[var(--text-muted)]">days</span>
          </div>
          <p className="mt-1 text-[11px] text-[var(--text-muted)]">
            Days with at least 1 submission
          </p>
        </div>

        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Total Submissions</span>
            <Activity className="h-4 w-4 text-[#3b82f6]" />
          </div>
          <div className="mt-2 flex items-baseline gap-2 font-mono">
            <span className="text-2xl font-bold text-[var(--text-primary)]">
              {stats.activity.total_submissions}
            </span>
            <span className="rounded bg-[var(--accept)]/15 px-1.5 py-0.5 text-[11px] font-semibold text-[var(--accept)]">
              {acceptRate}% AC
            </span>
          </div>
          <p className="mt-1 text-[11px] text-[var(--text-muted)]">
            {stats.activity.total_accepted} accepted submissions
          </p>
        </div>
      </section>

      {/* GitHub-Style 52-Week Contribution Heatmap */}
      <ContributionHeatmap
        days={stats.heatmap}
        availableYears={stats.available_years}
        selectedYear={selectedYear}
        onSelectYear={setSelectedYear}
        windowSubmissions={stats.activity.window_submissions}
        windowActiveDays={stats.activity.window_active_days}
      />

      {/* Middle Grid: Difficulty Donut + 4-Language Mastery */}
      <section className="grid gap-5 lg:grid-cols-2">
        <DifficultyDonut stats={stats.difficulty} />

        {/* 4-Language Mastery Breakdown */}
        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Code2 className="h-4 w-4 text-[#ffa116]" />
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                4-Language Mastery
              </h2>
            </div>
            <span className="text-xs text-[var(--text-muted)]">
              Unique problems solved
            </span>
          </div>

          <div className="space-y-3.5">
            {LANGUAGES.map((lang) => {
              const meta = LANGUAGE_META[lang];
              const count = stats.languages[lang] ?? 0;
              const pct = count > 0 ? Math.max(6, (count / maxLangSolved) * 100) : 0;
              return (
                <div
                  key={lang}
                  className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
                >
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <span
                        className="inline-flex h-6 w-7 items-center justify-center rounded font-mono text-[11px] font-bold text-white"
                        style={{ backgroundColor: meta.color }}
                      >
                        {meta.short}
                      </span>
                      <span className="font-semibold text-[var(--text-primary)]">
                        {meta.label}
                      </span>
                    </div>
                    <span className="font-mono text-xs text-[var(--text-secondary)]">
                      <strong className="text-sm text-[var(--text-primary)]">
                        {count}
                      </strong>{" "}
                      {count === 1 ? "problem" : "problems"}
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${pct}%`, backgroundColor: meta.color }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Topic Mastery Grid */}
      <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Target className="h-4 w-4 text-[var(--easy)]" />
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              DSA Topic Mastery
            </h2>
          </div>
          <span className="text-xs text-[var(--text-muted)]">
            {stats.topics.length} topics tracked
          </span>
        </div>

        {stats.topics.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">
            No topics imported yet.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {stats.topics.map((t) => {
              const pct = t.total > 0 ? Math.round((t.solved / t.total) * 100) : 0;
              return (
                <div
                  key={t.name}
                  className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="truncate font-medium text-[var(--text-primary)]">
                      {t.name}
                    </span>
                    <span className="shrink-0 font-mono text-[11px] text-[var(--text-secondary)]">
                      {t.solved}/{t.total}
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                    <div
                      className="h-full rounded-full bg-[#00b8a3] transition-all duration-300"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Separate SQL Mastery Section */}
      {stats.sql && (
        <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-[#38bdf8]" />
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                SQL Practice Progress
              </h2>
            </div>
            <div className="flex items-center gap-3 text-xs">
              <span className="font-mono text-[var(--text-secondary)]">
                <strong className="text-[var(--text-primary)]">
                  {stats.sql.total_solved}
                </strong>{" "}
                / {stats.sql.total_target} solved ({stats.sql.total_available} loaded)
              </span>
              <Link
                to="/sql"
                className="font-medium text-[#38bdf8] hover:underline"
              >
                Open SQL Bank →
              </Link>
            </div>
          </div>

          <div className="mb-4 grid grid-cols-3 gap-3">
            {(["Easy", "Medium", "Hard"] as const).map((diff) => {
              const info = stats.sql!.difficulty[diff];
              const pct = info.available > 0 ? Math.round((info.solved / info.available) * 100) : 0;
              const barColor =
                diff === "Easy" ? "#00b8a3" : diff === "Medium" ? "#ffc01e" : "#ff375f";
              return (
                <div
                  key={diff}
                  className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-[var(--text-primary)]">{diff}</span>
                    <span className="font-mono text-[var(--text-secondary)]">
                      {info.solved}/{info.available}
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${pct}%`, backgroundColor: barColor }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          {stats.sql.topics.length > 0 && (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {stats.sql.topics.map((t) => {
                const pct = t.total > 0 ? Math.round((t.solved / t.total) * 100) : 0;
                return (
                  <div
                    key={t.name}
                    className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2.5"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="truncate font-medium text-[var(--text-primary)]">
                        {t.name}
                      </span>
                      <span className="shrink-0 font-mono text-[11px] text-[var(--text-secondary)]">
                        {t.solved}/{t.total}
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                      <div
                        className="h-full rounded-full bg-[#38bdf8] transition-all duration-300"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* Separate Bash & Git Progress Sections */}
      {(stats.bash || stats.git) && (
        <section className="grid gap-5 lg:grid-cols-2">
          {stats.bash && (
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Terminal className="h-4 w-4 text-[#22c55e]" />
                  <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                    Bash Scripting Progress
                  </h2>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="font-mono text-[var(--text-secondary)]">
                    <strong className="text-[var(--text-primary)]">
                      {stats.bash.total_solved}
                    </strong>{" "}
                    / {stats.bash.total_target} solved ({stats.bash.total_available} loaded)
                  </span>
                  <Link
                    to="/bash"
                    className="font-medium text-[#22c55e] hover:underline"
                  >
                    Open Bash →
                  </Link>
                </div>
              </div>

              <div className="mb-4 grid grid-cols-3 gap-2.5">
                {(["Easy", "Medium", "Hard"] as const).map((diff) => {
                  const info = stats.bash!.difficulty[diff];
                  const pct =
                    info.target > 0
                      ? Math.round((info.solved / info.target) * 100)
                      : 0;
                  const barColor =
                    diff === "Easy"
                      ? "#00b8a3"
                      : diff === "Medium"
                      ? "#ffc01e"
                      : "#ff375f";
                  return (
                    <div
                      key={diff}
                      className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-2.5"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-[var(--text-primary)]">
                          {diff}
                        </span>
                        <span className="font-mono text-[11px] text-[var(--text-secondary)]">
                          {info.solved}/{info.target}
                        </span>
                      </div>
                      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                        <div
                          className="h-full rounded-full transition-all duration-300"
                          style={{ width: `${pct}%`, backgroundColor: barColor }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {stats.bash.topics.length > 0 && (
                <div className="grid gap-2 sm:grid-cols-2">
                  {stats.bash.topics.slice(0, 8).map((t) => {
                    const pct =
                      t.total > 0 ? Math.round((t.solved / t.total) * 100) : 0;
                    return (
                      <div
                        key={t.name}
                        className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2"
                      >
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="truncate font-medium text-[var(--text-primary)]">
                            {t.name}
                          </span>
                          <span className="shrink-0 font-mono text-[11px] text-[var(--text-secondary)]">
                            {t.solved}/{t.total}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                          <div
                            className="h-full rounded-full bg-[#22c55e] transition-all duration-300"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {stats.git && (
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <GitBranch className="h-4 w-4 text-[#f97316]" />
                  <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                    Git CLI Progress
                  </h2>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="font-mono text-[var(--text-secondary)]">
                    <strong className="text-[var(--text-primary)]">
                      {stats.git.total_solved}
                    </strong>{" "}
                    / {stats.git.total_target} solved ({stats.git.total_available} loaded)
                  </span>
                  <Link
                    to="/git"
                    className="font-medium text-[#f97316] hover:underline"
                  >
                    Open Git →
                  </Link>
                </div>
              </div>

              <div className="mb-4 grid grid-cols-3 gap-2.5">
                {(["Easy", "Medium", "Hard"] as const).map((diff) => {
                  const info = stats.git!.difficulty[diff];
                  const denom = Math.max(1, info.available || info.target);
                  const pct = Math.round((info.solved / denom) * 100);
                  const barColor =
                    diff === "Easy"
                      ? "#00b8a3"
                      : diff === "Medium"
                      ? "#ffc01e"
                      : "#ff375f";
                  return (
                    <div
                      key={diff}
                      className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-2.5"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-[var(--text-primary)]">
                          {diff}
                        </span>
                        <span className="font-mono text-[11px] text-[var(--text-secondary)]">
                          {info.solved}/{info.available}
                        </span>
                      </div>
                      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                        <div
                          className="h-full rounded-full transition-all duration-300"
                          style={{ width: `${pct}%`, backgroundColor: barColor }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {stats.git.topics.length > 0 && (
                <div className="grid gap-2 sm:grid-cols-2">
                  {stats.git.topics.slice(0, 8).map((t) => {
                    const pct =
                      t.total > 0 ? Math.round((t.solved / t.total) * 100) : 0;
                    return (
                      <div
                        key={t.name}
                        className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2"
                      >
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="truncate font-medium text-[var(--text-primary)]">
                            {t.name}
                          </span>
                          <span className="shrink-0 font-mono text-[11px] text-[var(--text-secondary)]">
                            {t.solved}/{t.total}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                          <div
                            className="h-full rounded-full bg-[#f97316] transition-all duration-300"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {/* Separate System Design Progress Section */}
      {stats.system_design && (
        <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Network className="h-4 w-4 text-[#c084fc]" />
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                System Design Progress
              </h2>
            </div>
            <div className="flex items-center gap-3 text-xs">
              <span className="font-mono text-[var(--text-secondary)]">
                <strong className="text-[var(--text-primary)]">
                  {stats.system_design.total_solved}
                </strong>{" "}
                / {stats.system_design.total_target} completed ({stats.system_design.total_available} loaded)
              </span>
              <Link
                to="/system-design"
                className="font-medium text-[#c084fc] hover:underline"
              >
                Open SD Bank →
              </Link>
            </div>
          </div>

          <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {(["Easy", "Medium"] as const).map((diff) => {
              const info = stats.system_design!.difficulty[diff];
              const pct =
                info.available > 0
                  ? Math.round((info.solved / info.available) * 100)
                  : 0;
              const barColor = diff === "Easy" ? "#00b8a3" : "#ffc01e";
              return (
                <div
                  key={diff}
                  className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-[var(--text-primary)]">
                      {diff} Tier
                    </span>
                    <span className="font-mono text-[var(--text-secondary)]">
                      {info.solved}/{info.available}
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${pct}%`, backgroundColor: barColor }}
                    />
                  </div>
                </div>
              );
            })}
            <div className="col-span-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3">
              <div className="mb-1.5 flex items-center justify-between text-xs">
                <span className="font-semibold text-[var(--text-primary)]">
                  4-Language Lab Mastery
                </span>
                <span className="font-mono text-[11px] text-[var(--text-muted)]">
                  {stats.system_design.total_code_accepted} AC runs
                </span>
              </div>
              <div className="grid grid-cols-4 gap-2">
                {LANGUAGES.map((lang) => (
                  <div
                    key={lang}
                    className="flex items-center justify-between rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-1 font-mono text-[11px]"
                  >
                    <span style={{ color: LANGUAGE_META[lang].color }}>
                      {LANGUAGE_META[lang].short}
                    </span>
                    <span className="font-bold text-[var(--text-primary)]">
                      {stats.system_design!.languages[lang] ?? 0}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {stats.system_design.topics.length > 0 && (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {stats.system_design.topics.slice(0, 12).map((t) => {
                const pct =
                  t.total > 0 ? Math.round((t.solved / t.total) * 100) : 0;
                return (
                  <div
                    key={t.name}
                    className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2.5"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="truncate font-medium text-[var(--text-primary)]">
                        {t.name}
                      </span>
                      <span className="shrink-0 font-mono text-[11px] text-[var(--text-secondary)]">
                        {t.solved}/{t.total}
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                      <div
                        className="h-full rounded-full bg-[#a855f7] transition-all duration-300"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* Recent Submissions List (DSA / SQL / System Design switcher) */}
      <section className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] px-3.5 py-3 sm:px-5 sm:py-3.5">
          <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2.5 sm:gap-3">
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Recent Activity
            </h2>
            <div className="no-scrollbar flex max-w-full overflow-x-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setSubTab("dsa")}
                className={`shrink-0 cursor-pointer whitespace-nowrap rounded-md px-2.5 py-1 font-medium transition-colors ${
                  subTab === "dsa"
                    ? "bg-[var(--bg-surface)] text-[#ffa116] shadow-xs"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                DSA ({recentSubs.length})
              </button>
              <button
                type="button"
                onClick={() => setSubTab("sql")}
                className={`shrink-0 cursor-pointer whitespace-nowrap rounded-md px-2.5 py-1 font-medium transition-colors ${
                  subTab === "sql"
                    ? "bg-[var(--bg-surface)] text-[#38bdf8] shadow-xs"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                SQL ({recentSqlSubs.length})
              </button>
              <button
                type="button"
                onClick={() => setSubTab("bash")}
                className={`shrink-0 cursor-pointer whitespace-nowrap rounded-md px-2.5 py-1 font-medium transition-colors ${
                  subTab === "bash"
                    ? "bg-[var(--bg-surface)] text-[#22c55e] shadow-xs"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                Bash ({recentBashSubs.length})
              </button>
              <button
                type="button"
                onClick={() => setSubTab("git")}
                className={`shrink-0 cursor-pointer whitespace-nowrap rounded-md px-2.5 py-1 font-medium transition-colors ${
                  subTab === "git"
                    ? "bg-[var(--bg-surface)] text-[#f97316] shadow-xs"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                Git ({recentGitSubs.length})
              </button>
              <button
                type="button"
                onClick={() => setSubTab("sd")}
                className={`shrink-0 cursor-pointer whitespace-nowrap rounded-md px-2.5 py-1 font-medium transition-colors ${
                  subTab === "sd"
                    ? "bg-[var(--bg-surface)] text-[#c084fc] shadow-xs"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                SD ({recentSdAttempts.length})
              </button>
            </div>
          </div>
          <span className="text-xs text-[var(--text-muted)]">
            {subTab === "dsa"
              ? "Click any row to inspect submitted code"
              : subTab === "sql"
              ? "Click a problem to reopen query workspace"
              : subTab === "bash" || subTab === "git"
              ? "Click a challenge to reopen shell workspace"
              : "Click a prompt to reopen architecture studio"}
          </span>
        </div>

        {subTab === "bash" || subTab === "git" ? (
          (subTab === "bash" ? recentBashSubs : recentGitSubs).length === 0 ? (
            <div className="py-12 text-center text-xs text-[var(--text-muted)]">
              No {subTab === "bash" ? "Bash" : "Git"} submissions recorded yet.{" "}
              <Link
                to={subTab === "bash" ? "/bash" : "/git"}
                className="font-semibold hover:underline"
                style={{ color: subTab === "bash" ? "#22c55e" : "#f97316" }}
              >
                Open the {subTab === "bash" ? "Bash" : "Git"} bank to get started
              </Link>
              .
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                    <th className="py-2.5 pr-3 pl-5">
                      {subTab === "bash" ? "Bash Challenge" : "Git Challenge"}
                    </th>
                    <th className="px-3 py-2.5">Difficulty</th>
                    <th className="px-3 py-2.5">Verdict</th>
                    <th className="px-3 py-2.5">Cases</th>
                    <th className="px-3 py-2.5">Runtime</th>
                    <th className="py-2.5 pr-5 pl-3 text-right">Submitted</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-default)]">
                  {(subTab === "bash" ? recentBashSubs : recentGitSubs).map((sub) => (
                    <tr
                      key={sub.id}
                      className="transition-colors hover:bg-[var(--bg-surface-hover)]"
                    >
                      <td className="py-3 pr-3 pl-5">
                        {sub.problem_slug ? (
                          <Link
                            to={`/${sub.track}/${sub.problem_slug}`}
                            className="font-medium text-[var(--text-primary)] hover:underline"
                          >
                            <span className="mr-1.5 font-mono text-[var(--text-muted)]">
                              {sub.problem_number}.
                            </span>
                            {sub.problem_title}
                          </Link>
                        ) : (
                          <span>#{sub.problem_id}</span>
                        )}
                      </td>
                      <td className="px-3 py-3">
                        {sub.problem_difficulty && (
                          <DifficultyBadge difficulty={sub.problem_difficulty} compact />
                        )}
                      </td>
                      <td className="px-3 py-3">
                        <VerdictText verdict={sub.status} />
                      </td>
                      <td className="px-3 py-3 font-mono text-[var(--text-secondary)]">
                        {sub.passed_cases}/{sub.total_cases}
                      </td>
                      <td className="px-3 py-3 font-mono text-[var(--text-secondary)]">
                        {sub.runtime_ms !== null ? `${sub.runtime_ms} ms` : "—"}
                      </td>
                      <td className="py-3 pr-5 pl-3 text-right font-mono text-[11px] text-[var(--text-muted)]">
                        {sub.submitted_at}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : subTab === "sd" ? (
          recentSdAttempts.length === 0 ? (
            <div className="py-12 text-center text-xs text-[var(--text-muted)]">
              No System Design snapshots recorded yet.{" "}
              <Link
                to="/system-design"
                className="font-semibold text-[#c084fc] hover:underline"
              >
                Open the System Design bank to start sketching
              </Link>
              .
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                    <th className="py-2.5 pr-3 pl-5">Design Prompt</th>
                    <th className="px-3 py-2.5">Tier</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5">Readiness</th>
                    <th className="px-3 py-2.5">Rubric</th>
                    <th className="py-2.5 pr-5 pl-3 text-right">Saved</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-default)]">
                  {recentSdAttempts.map((att) => (
                    <tr
                      key={att.id}
                      className="transition-colors hover:bg-[var(--bg-surface-hover)]"
                    >
                      <td className="py-3 pr-3 pl-5">
                        <Link
                          to={`/system-design/${att.problem_slug}`}
                          className="font-medium text-[var(--text-primary)] hover:text-[#c084fc]"
                        >
                          <span className="mr-1.5 font-mono text-[var(--text-muted)]">
                            {att.problem_number}.
                          </span>
                          {att.problem_title}
                        </Link>
                      </td>
                      <td className="px-3 py-3">
                        <DifficultyBadge difficulty={att.problem_difficulty} compact />
                      </td>
                      <td className="px-3 py-3">
                        <span
                          className={`font-semibold ${
                            att.completed
                              ? "text-[var(--accept)]"
                              : "text-[var(--medium)]"
                          }`}
                        >
                          {att.completed ? "Completed" : "Snapshot"}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-[var(--text-secondary)]">
                        {att.readiness}
                      </td>
                      <td className="px-3 py-3 font-mono text-[var(--text-secondary)]">
                        {att.checked_count}/{att.total_checks}
                      </td>
                      <td className="py-3 pr-5 pl-3 text-right font-mono text-[11px] text-[var(--text-muted)]">
                        {att.submitted_at}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : subTab === "sql" ? (
          recentSqlSubs.length === 0 ? (
            <div className="py-12 text-center text-xs text-[var(--text-muted)]">
              No SQL submissions recorded yet.{" "}
              <Link to="/sql" className="font-semibold text-[#38bdf8] hover:underline">
                Open the SQL bank to try a query
              </Link>
              .
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                    <th className="py-2.5 pr-3 pl-5">SQL Problem</th>
                    <th className="px-3 py-2.5">Difficulty</th>
                    <th className="px-3 py-2.5">Verdict</th>
                    <th className="px-3 py-2.5">Cases</th>
                    <th className="px-3 py-2.5">Runtime</th>
                    <th className="py-2.5 pr-5 pl-3 text-right">Submitted</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-default)]">
                  {recentSqlSubs.map((sub) => (
                    <tr
                      key={sub.id}
                      className="transition-colors hover:bg-[var(--bg-surface-hover)]"
                    >
                      <td className="py-3 pr-3 pl-5">
                        {sub.problem_slug ? (
                          <Link
                            to={`/sql/${sub.problem_slug}`}
                            className="font-medium text-[var(--text-primary)] hover:text-[#38bdf8]"
                          >
                            <span className="mr-1.5 font-mono text-[var(--text-muted)]">
                              {sub.problem_number}.
                            </span>
                            {sub.problem_title}
                          </Link>
                        ) : (
                          <span>SQL #{sub.problem_id}</span>
                        )}
                      </td>
                      <td className="px-3 py-3">
                        {sub.problem_difficulty && (
                          <DifficultyBadge difficulty={sub.problem_difficulty} compact />
                        )}
                      </td>
                      <td className="px-3 py-3">
                        <VerdictText verdict={sub.status} />
                      </td>
                      <td className="px-3 py-3 font-mono text-[var(--text-secondary)]">
                        {sub.passed_cases}/{sub.total_cases}
                      </td>
                      <td className="px-3 py-3 font-mono text-[var(--text-secondary)]">
                        {sub.runtime_ms !== null ? `${sub.runtime_ms} ms` : "—"}
                      </td>
                      <td className="py-3 pr-5 pl-3 text-right font-mono text-[11px] text-[var(--text-muted)]">
                        {sub.submitted_at}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : recentSubs.length === 0 ? (
          <div className="py-12 text-center text-xs text-[var(--text-muted)]">
            No submissions recorded yet.{" "}
            <Link to="/problems" className="font-semibold text-[#ffa116] hover:underline">
              Pick a problem to get started
            </Link>
            .
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                  <th className="py-2.5 pr-3 pl-5">Problem</th>
                  <th className="px-3 py-2.5">Difficulty</th>
                  <th className="px-3 py-2.5">Verdict</th>
                  <th className="px-3 py-2.5">Language</th>
                  <th className="px-3 py-2.5">Cases</th>
                  <th className="px-3 py-2.5">Runtime</th>
                  <th className="py-2.5 pr-5 pl-3 text-right">Submitted</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-default)]">
                {recentSubs.map((sub) => (
                  <tr
                    key={sub.id}
                    onClick={() => setInspectSub(sub)}
                    className="cursor-pointer transition-colors hover:bg-[var(--bg-surface-hover)]"
                  >
                    <td className="py-3 pr-3 pl-5">
                      {sub.problem_slug ? (
                        <Link
                          to={`/problems/${sub.problem_slug}`}
                          onClick={(e) => e.stopPropagation()}
                          className="font-medium text-[var(--text-primary)] hover:text-[#ffa116]"
                        >
                          <span className="mr-1.5 font-mono text-[var(--text-muted)]">
                            {sub.problem_number}.
                          </span>
                          {sub.problem_title}
                        </Link>
                      ) : (
                        <span>Problem #{sub.problem_id}</span>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      {sub.problem_difficulty && (
                        <DifficultyBadge difficulty={sub.problem_difficulty} compact />
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <VerdictText verdict={sub.status} />
                    </td>
                    <td className="px-3 py-3">
                      <span className="rounded bg-[var(--bg-surface-elevated)] px-2 py-0.5 font-mono text-[11px]">
                        {LANGUAGE_META[sub.language].label}
                      </span>
                    </td>
                    <td className="px-3 py-3 font-mono text-[var(--text-secondary)]">
                      {sub.passed_cases}/{sub.total_cases}
                    </td>
                    <td className="px-3 py-3 font-mono text-[var(--text-secondary)]">
                      {sub.runtime_ms !== null ? (
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3 opacity-60" />
                          {sub.runtime_ms} ms
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-3 pr-5 pl-3 text-right font-mono text-[11px] text-[var(--text-muted)]">
                      {sub.submitted_at}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <SubmissionModal
        submission={inspectSub}
        onClose={() => setInspectSub(null)}
      />
    </main>
  );
}

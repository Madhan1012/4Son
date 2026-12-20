import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Award,
  CalendarDays,
  Clock,
  Code2,
  Database,
  Flame,
  Loader2,
  Target,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api, LANGUAGE_META } from "../lib/api";
import type { Language, ProfileStats, SqlSubmission, Submission } from "../types/api";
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
  const [subTab, setSubTab] = useState<"dsa" | "sql">("dsa");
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
        const [st, subs, sqlSubs] = await Promise.all([
          api.getProfileStats(activeProfile.id, selectedYear),
          api.getSubmissions({ profile_id: activeProfile.id, limit: 25 }),
          api.getSqlSubmissions({ profile_id: activeProfile.id, limit: 25 }),
        ]);
        if (!cancelled) {
          setStats(st);
          setRecentSubs(subs);
          setRecentSqlSubs(sqlSubs);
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
    <main className="mx-auto max-w-[1380px] space-y-5 px-4 py-6">
      {/* Profile Identity Header */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5">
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

      {/* Recent Submissions List (DSA / SQL switcher) */}
      <section className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] px-5 py-3.5">
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Recent Submissions
            </h2>
            <div className="flex rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setSubTab("dsa")}
                className={`cursor-pointer rounded-md px-2.5 py-1 font-medium transition-colors ${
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
                className={`cursor-pointer rounded-md px-2.5 py-1 font-medium transition-colors ${
                  subTab === "sql"
                    ? "bg-[var(--bg-surface)] text-[#38bdf8] shadow-xs"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                SQL ({recentSqlSubs.length})
              </button>
            </div>
          </div>
          <span className="text-xs text-[var(--text-muted)]">
            {subTab === "dsa" ? "Click any row to inspect submitted code" : "Click a problem to reopen query workspace"}
          </span>
        </div>

        {subTab === "sql" ? (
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

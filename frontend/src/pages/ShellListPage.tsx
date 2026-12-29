import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Bookmark,
  CheckCircle2,
  CircleDot,
  Eye,
  EyeOff,
  GitBranch,
  RotateCcw,
  Search,
  Shuffle,
  Tag,
  Terminal,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import type { ShellProblemListResponse, ShellTrack } from "../types/api";
import {
  DifficultyBadge,
  GradeModeBadge,
  SourceBadge,
} from "../components/Badges";

export function ShellListPage({ track }: { track: ShellTrack }) {
  const { activeProfile, shellToolchains } = useApp();
  const navigate = useNavigate();

  const [data, setData] = useState<ShellProblemListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [status, setStatus] = useState("");
  const [source, setSource] = useState("");
  const [topic, setTopic] = useState("");
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [showTags, setShowTags] = useState(true);
  const [pickingRandom, setPickingRandom] = useState(false);

  const isGit = track === "git";
  const accent = isGit ? "#f97316" : "#22c55e";
  const basePath = isGit ? "/git" : "/bash";
  const Icon = isGit ? GitBranch : Terminal;

  const hasFilters = Boolean(
    search || difficulty || status || source || topic || bookmarkedOnly
  );

  // Reset filters when switching between /bash and /git
  useEffect(() => {
    setSearch("");
    setDifficulty("");
    setStatus("");
    setSource("");
    setTopic("");
    setBookmarkedOnly(false);
    setData(null);
  }, [track]);

  useEffect(() => {
    if (!activeProfile) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getShellProblems(
          {
            track,
            profile_id: activeProfile.id,
            difficulty: difficulty || undefined,
            source: source || undefined,
            topic: topic || undefined,
            status: status || undefined,
            search: search.trim() || undefined,
            bookmarked: bookmarkedOnly || undefined,
          },
          controller.signal
        );
        if (!controller.signal.aborted) setData(res);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (!controller.signal.aborted) {
          setError(
            err instanceof Error
              ? err.message
              : `Failed to load ${track.toUpperCase()} problems.`
          );
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 80);

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [activeProfile, track, difficulty, source, topic, status, search, bookmarkedOnly]);

  const handlePickRandom = async () => {
    if (!activeProfile) return;
    setPickingRandom(true);
    try {
      const picked = await api.getRandomShellProblem({
        track,
        profile_id: activeProfile.id,
        difficulty: difficulty || undefined,
        source: source || undefined,
        topic: topic || undefined,
      });
      navigate(`${basePath}/${picked.slug}`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `No matching ${track.toUpperCase()} problems available.`
      );
    } finally {
      setPickingRandom(false);
    }
  };

  const resetFilters = () => {
    setSearch("");
    setDifficulty("");
    setStatus("");
    setSource("");
    setTopic("");
    setBookmarkedOnly(false);
  };

  const solved = data?.solved_counts ?? { Total: 0, Easy: 0, Medium: 0, Hard: 0 };
  const available = data?.counts ?? { Total: 0, Easy: 0, Medium: 0, Hard: 0 };
  const targets = data?.targets ??
    (isGit
      ? { Total: 40, Easy: 15, Medium: 15, Hard: 10 }
      : { Total: 100, Easy: 50, Medium: 30, Hard: 20 });

  const progressCards = [
    {
      label: isGit ? "Git Total" : "Bash Total",
      solved: solved.Total ?? 0,
      denom: targets.Total,
      sub: `${available.Total ?? 0} loaded`,
      barColor: accent,
      textColor: "text-[var(--text-primary)]",
    },
    {
      label: "Easy",
      solved: solved.Easy ?? 0,
      denom: isGit ? Math.max(1, available.Easy || targets.Easy) : targets.Easy,
      displayDenom: isGit ? available.Easy ?? 0 : targets.Easy,
      sub: `${available.Easy ?? 0} loaded`,
      barColor: "#00b8a3",
      textColor: "text-[var(--easy)]",
    },
    {
      label: "Medium",
      solved: solved.Medium ?? 0,
      denom: isGit ? Math.max(1, available.Medium || targets.Medium) : targets.Medium,
      displayDenom: isGit ? available.Medium ?? 0 : targets.Medium,
      sub: `${available.Medium ?? 0} loaded`,
      barColor: "#ffc01e",
      textColor: "text-[var(--medium)]",
    },
    {
      label: "Hard",
      solved: solved.Hard ?? 0,
      denom: isGit ? Math.max(1, available.Hard || targets.Hard) : targets.Hard,
      displayDenom: isGit ? available.Hard ?? 0 : targets.Hard,
      sub: `${available.Hard ?? 0} loaded`,
      barColor: "#ff375f",
      textColor: "text-[var(--hard)]",
    },
  ];

  const sandboxLabel =
    shellToolchains?.sandbox_mode === "bubblewrap"
      ? "bubblewrap (isolated)"
      : "rlimit sandbox";

  return (
    <main className="mx-auto max-w-[1380px] px-3 py-4 sm:px-4 sm:py-6">
      {/* Top Progress Summary Bar */}
      <section className="mb-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5 sm:mb-5 sm:p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span
              className="flex h-8 w-8 items-center justify-center rounded-lg border"
              style={{
                borderColor: `${accent}55`,
                backgroundColor: `${accent}1e`,
                color: accent,
              }}
            >
              <Icon className="h-4 w-4" />
            </span>
            <div>
              <h1 className="text-sm font-bold text-[var(--text-primary)]">
                {isGit ? "Git CLI Practice Bank" : "Bash Scripting Practice Bank"}
              </h1>
              <p className="text-[11px] text-[var(--text-muted)]">
                {isGit
                  ? "Hands-on local Git repositories, branching, rebasing, conflict resolution & history recovery"
                  : "POSIX/GNU shell pipelines, log forensics, permissions & filesystem automation"}{" "}
                · <span className="font-mono text-[var(--text-secondary)]">{sandboxLabel}</span>
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handlePickRandom}
            disabled={pickingRandom}
            className="flex cursor-pointer items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-[#101814] shadow-sm transition-opacity hover:opacity-90 disabled:opacity-50"
            style={{ backgroundColor: accent }}
          >
            <Shuffle className="h-3.5 w-3.5" />
            <span>{pickingRandom ? "Picking..." : "Pick One"}</span>
          </button>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {progressCards.map((c) => {
            const pct = Math.min(100, (c.solved / Math.max(1, c.denom)) * 100);
            const shownDenom = c.displayDenom !== undefined ? c.displayDenom : c.denom;
            return (
              <div
                key={c.label}
                className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3.5 py-2.5"
              >
                <div className="flex items-baseline justify-between">
                  <span className={`text-xs font-semibold ${c.textColor}`}>{c.label}</span>
                  <span className="text-[11px] text-[var(--text-muted)]">{c.sub}</span>
                </div>
                <div className="mt-1 flex items-baseline gap-1 font-mono">
                  <span className="text-lg font-bold text-[var(--text-primary)]">
                    {c.solved}
                  </span>
                  <span className="text-xs text-[var(--text-muted)]">/ {shownDenom}</span>
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-default)]">
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{ width: `${pct}%`, backgroundColor: c.barColor }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Topic Filter Pills */}
      {data && data.topics.length > 0 && (
        <section className="mb-4 flex items-center gap-2 overflow-x-auto pb-1.5">
          <button
            type="button"
            onClick={() => setTopic("")}
            className="shrink-0 cursor-pointer rounded-full border px-3 py-1 text-xs font-medium transition-colors"
            style={
              topic === ""
                ? { borderColor: accent, backgroundColor: `${accent}24`, color: accent }
                : undefined
            }
          >
            All {isGit ? "Git" : "Bash"} Topics
            <span className="ml-1.5 font-mono text-[11px] opacity-75">
              {available.Total ?? 0}
            </span>
          </button>
          {data.topics.map((t) => {
            const active = topic === t.name;
            return (
              <button
                key={t.name}
                type="button"
                onClick={() => setTopic(active ? "" : t.name)}
                style={
                  active
                    ? { borderColor: accent, backgroundColor: `${accent}24`, color: accent }
                    : undefined
                }
                className={`shrink-0 cursor-pointer rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                  active
                    ? ""
                    : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                }`}
              >
                {t.name}
                <span className="ml-1.5 font-mono text-[11px] opacity-75">{t.count}</span>
              </button>
            );
          })}
        </section>
      )}

      {/* Filter Bar */}
      <section className="mb-4 flex flex-wrap items-center gap-2 sm:gap-2.5">
        <div className="relative w-full min-w-0 sm:min-w-[220px] sm:flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={`Search ${isGit ? "Git" : "Bash"} challenges by #, title, or topic...`}
            aria-label={`Search ${track} questions`}
            className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] py-2 pr-3 pl-9 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
          />
        </div>

        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          aria-label="Filter by difficulty"
          className="cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none"
        >
          <option value="">Difficulty</option>
          <option value="Easy">Easy</option>
          <option value="Medium">Medium</option>
          <option value="Hard">Hard</option>
        </select>

        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          aria-label="Filter by status"
          className="cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none"
        >
          <option value="">Status</option>
          <option value="Todo">Todo</option>
          <option value="Solved">Solved</option>
          <option value="Attempted">Attempted</option>
        </select>

        <select
          value={source}
          onChange={(e) => setSource(e.target.value)}
          aria-label="Filter by source"
          className="cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none"
        >
          <option value="">Source</option>
          <option value="4Son Original">4Son Original</option>
          <option value="LinuxLab">LinuxLab</option>
          <option value="GitLab">GitLab</option>
          <option value="LeetCode">LeetCode</option>
          <option value="HackerRank">HackerRank</option>
        </select>

        <button
          type="button"
          onClick={() => setBookmarkedOnly((b) => !b)}
          aria-pressed={bookmarkedOnly}
          className={`flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
            bookmarkedOnly
              ? "border-[#ffa116] bg-[#ffa116]/15 text-[var(--accent-text)]"
              : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
          }`}
        >
          <Bookmark className={`h-3.5 w-3.5 ${bookmarkedOnly ? "fill-current" : ""}`} />
          <span>Bookmarked</span>
        </button>

        <button
          type="button"
          onClick={() => setShowTags((s) => !s)}
          aria-pressed={showTags}
          className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
        >
          {showTags ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
          <span>Tags</span>
        </button>

        {hasFilters && (
          <button
            type="button"
            onClick={resetFilters}
            className="flex cursor-pointer items-center gap-1 rounded-lg px-2.5 py-2 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset</span>
          </button>
        )}
      </section>

      {error && (
        <div className="mb-4 rounded-lg border border-[var(--hard)]/40 bg-[var(--hard)]/10 px-4 py-3 text-xs text-[var(--hard)]">
          {error}
        </div>
      )}

      {/* Problem List: Mobile Cards (<md) + Desktop Table (md+) */}
      <section className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
        <div className="divide-y divide-[var(--border-default)] md:hidden">
          {loading && !data ? (
            <div className="py-10 text-center text-xs text-[var(--text-muted)]">
              Loading local {isGit ? "Git" : "Bash"} question bank...
            </div>
          ) : data && data.problems.length === 0 ? (
            <div className="py-10 text-center text-xs text-[var(--text-muted)]">
              No {isGit ? "Git" : "Bash"} problems match your current filters.
            </div>
          ) : (
            data?.problems.map((p) => (
              <div key={p.id} className="space-y-2 px-3.5 py-3">
                <div className="flex items-start justify-between gap-2">
                  <Link
                    to={`${basePath}/${p.slug}`}
                    className="flex min-w-0 flex-1 items-start gap-2 text-sm font-medium text-[var(--text-primary)]"
                  >
                    <span className="mt-0.5 shrink-0">
                      {p.status === "Solved" ? (
                        <CheckCircle2 className="h-4 w-4 text-[var(--accept)]" aria-label="Solved" />
                      ) : p.status === "Attempted" ? (
                        <CircleDot className="h-4 w-4 text-[var(--medium)]" aria-label="Attempted" />
                      ) : (
                        <span className="inline-block h-4 w-4 rounded-full border border-[var(--border-strong)]/60" aria-label="Todo" />
                      )}
                    </span>
                    <span className="min-w-0 leading-snug">
                      <span className="mr-1 font-mono text-xs text-[var(--text-muted)]">
                        {p.number}.
                      </span>
                      {p.title}
                    </span>
                  </Link>
                  <div className="flex shrink-0 items-center gap-1.5">
                    {p.is_bookmarked && (
                      <Bookmark className="h-3.5 w-3.5 fill-[#ffa116] text-[#ffa116]" />
                    )}
                    <DifficultyBadge difficulty={p.difficulty} compact />
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 pl-6">
                  <GradeModeBadge mode={p.grade_mode} />
                  <SourceBadge source={p.source} />
                  {showTags &&
                    p.topics.slice(0, 2).map((t) => (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setTopic(topic === t ? "" : t)}
                        className="rounded bg-[var(--bg-surface-elevated)] px-1.5 py-0.5 text-[10px] text-[var(--text-secondary)]"
                      >
                        {t}
                      </button>
                    ))}
                </div>
              </div>
            ))
          )}
        </div>

        <div className="hidden overflow-x-auto md:block">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)] text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                <th className="w-12 py-3 pr-2 pl-4 text-center">Status</th>
                <th className="py-3 px-3">Title</th>
                <th className="w-32 py-3 px-3">Source</th>
                {showTags && <th className="py-3 px-3">Topics</th>}
                <th className="w-28 py-3 px-3">Grade Mode</th>
                <th className="w-24 py-3 pr-4 pl-3 text-right">Difficulty</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-default)]">
              {loading && !data ? (
                <tr>
                  <td
                    colSpan={showTags ? 6 : 5}
                    className="py-12 text-center text-xs text-[var(--text-muted)]"
                  >
                    Loading local {isGit ? "Git" : "Bash"} question bank...
                  </td>
                </tr>
              ) : data && data.problems.length === 0 ? (
                <tr>
                  <td
                    colSpan={showTags ? 6 : 5}
                    className="py-12 text-center text-xs text-[var(--text-muted)]"
                  >
                    No {isGit ? "Git" : "Bash"} problems match your current filters.
                  </td>
                </tr>
              ) : (
                data?.problems.map((p, idx) => (
                  <tr
                    key={p.id}
                    onMouseEnter={() =>
                      activeProfile &&
                      api.prefetchShellProblemDetail(p.slug, activeProfile.id)
                    }
                    className={`transition-colors hover:bg-[var(--bg-surface-hover)] ${
                      idx % 2 === 1 ? "bg-[var(--bg-subtle)]/40" : ""
                    }`}
                  >
                    <td className="py-3 pr-2 pl-4 text-center">
                      {p.status === "Solved" ? (
                        <CheckCircle2
                          className="mx-auto h-4 w-4 text-[var(--accept)]"
                          aria-label="Solved"
                        />
                      ) : p.status === "Attempted" ? (
                        <CircleDot
                          className="mx-auto h-4 w-4 text-[var(--medium)]"
                          aria-label="Attempted"
                        />
                      ) : (
                        <span className="inline-block h-4 w-4" aria-label="Todo" />
                      )}
                    </td>

                    <td className="py-3 px-3">
                      <div className="flex items-center gap-2">
                        <Link
                          to={`${basePath}/${p.slug}`}
                          className="font-medium text-[var(--text-primary)] transition-colors hover:underline"
                        >
                          <span className="mr-1.5 font-mono text-xs text-[var(--text-muted)]">
                            {p.number}.
                          </span>
                          {p.title}
                        </Link>
                        {p.is_bookmarked && (
                          <Bookmark
                            className="h-3.5 w-3.5 shrink-0 fill-[#ffa116] text-[#ffa116]"
                            aria-label="Bookmarked"
                          />
                        )}
                      </div>
                    </td>

                    <td className="py-3 px-3">
                      <SourceBadge source={p.source} />
                    </td>

                    {showTags && (
                      <td className="py-3 px-3">
                        <div className="flex flex-wrap items-center gap-1">
                          {p.topics.slice(0, 3).map((t) => (
                            <button
                              key={t}
                              type="button"
                              onClick={() => setTopic(topic === t ? "" : t)}
                              className="inline-flex cursor-pointer items-center gap-1 rounded bg-[var(--bg-surface-elevated)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
                            >
                              <Tag className="h-2.5 w-2.5 opacity-60" />
                              {t}
                            </button>
                          ))}
                        </div>
                      </td>
                    )}

                    <td className="py-3 px-3">
                      <GradeModeBadge mode={p.grade_mode} />
                    </td>

                    <td className="py-3 pr-4 pl-3 text-right">
                      <DifficultyBadge difficulty={p.difficulty} compact />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

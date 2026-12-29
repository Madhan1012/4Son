import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Bookmark,
  CheckCircle2,
  CircleDot,
  Eye,
  EyeOff,
  Network,
  RotateCcw,
  Search,
  Shuffle,
  Tag,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import type { SdProblemListResponse } from "../types/api";
import { DifficultyBadge, LangMiniBadge } from "../components/Badges";

const DOMAIN_STYLES: Record<string, string> = {
  AI: "border-[#a855f7]/35 bg-[#a855f7]/12 text-[#c084fc]",
  Servers: "border-[#38bdf8]/35 bg-[#38bdf8]/12 text-[#38bdf8]",
  Harnesses: "border-[#ffa116]/35 bg-[#ffa116]/12 text-[#ffa116]",
};

export function SystemDesignListPage() {
  const { activeProfile } = useApp();
  const navigate = useNavigate();

  const [data, setData] = useState<SdProblemListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [status, setStatus] = useState("");
  const [domain, setDomain] = useState("");
  const [topic, setTopic] = useState("");
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [showTags, setShowTags] = useState(true);
  const [pickingRandom, setPickingRandom] = useState(false);

  const hasFilters = Boolean(
    search || difficulty || status || domain || topic || bookmarkedOnly
  );

  useEffect(() => {
    if (!activeProfile) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getSdProblems(
          {
            profile_id: activeProfile.id,
            difficulty: difficulty || undefined,
            domain: domain || undefined,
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
              : "Failed to load System Design questions."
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
  }, [activeProfile, difficulty, domain, topic, status, search, bookmarkedOnly]);

  const handlePickRandom = async () => {
    if (!activeProfile) return;
    setPickingRandom(true);
    try {
      const picked = await api.getRandomSdProblem({
        profile_id: activeProfile.id,
        difficulty: difficulty || undefined,
        domain: domain || undefined,
        topic: topic || undefined,
      });
      navigate(`/system-design/${picked.slug}`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No matching System Design questions available."
      );
    } finally {
      setPickingRandom(false);
    }
  };

  const resetFilters = () => {
    setSearch("");
    setDifficulty("");
    setStatus("");
    setDomain("");
    setTopic("");
    setBookmarkedOnly(false);
  };

  const solved = data?.solved_counts ?? { Total: 0, Easy: 0, Medium: 0, Hard: 0 };
  const available = data?.counts ?? { Total: 0, Easy: 0, Medium: 0, Hard: 0 };
  const totalTarget = data?.total_target ?? 20;

  const progressCards = [
    {
      label: "System Design",
      solved: solved.Total ?? 0,
      denom: Math.max(1, totalTarget),
      displayDenom: totalTarget,
      sub: `${available.Total ?? 0} loaded`,
      barColor: "#a855f7",
      textColor: "text-[var(--text-primary)]",
    },
    {
      label: "Easy Tier",
      solved: solved.Easy ?? 0,
      denom: Math.max(1, available.Easy ?? 0),
      displayDenom: available.Easy ?? 0,
      sub: "foundational",
      barColor: "#00b8a3",
      textColor: "text-[var(--easy)]",
    },
    {
      label: "Medium Tier",
      solved: solved.Medium ?? 0,
      denom: Math.max(1, available.Medium ?? 0),
      displayDenom: available.Medium ?? 0,
      sub: "production scale",
      barColor: "#ffc01e",
      textColor: "text-[var(--medium)]",
    },
    {
      label: "4-Lang Ready",
      solved:
        data?.problems.filter((p) => p.solved_languages.length > 0).length ?? 0,
      denom: Math.max(1, available.Total ?? 0),
      displayDenom: available.Total ?? 0,
      sub: "Py · C · Rs · Jv",
      barColor: "#38bdf8",
      textColor: "text-[#38bdf8]",
    },
  ];

  return (
    <main className="mx-auto max-w-[1380px] px-3 py-4 sm:px-4 sm:py-6">
      {/* Top Progress Summary Bar */}
      <section className="mb-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5 sm:mb-5 sm:p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#a855f7]/35 bg-[#a855f7]/14 text-[#c084fc]">
              <Network className="h-4 w-4" />
            </span>
            <div>
              <h1 className="text-sm font-bold text-[var(--text-primary)]">
                System Design Practice Bank
              </h1>
              <p className="text-[11px] text-[var(--text-muted)]">
                Visual Mermaid architecture briefs, togglable Node-Arrow &amp; Free
                Whiteboard canvases, and 4-language (Python · C · Rust · Java) component
                labs
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handlePickRandom}
            disabled={pickingRandom}
            className="flex cursor-pointer items-center gap-2 rounded-lg bg-[#a855f7] px-4 py-2 text-xs font-semibold text-white shadow-sm transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            <Shuffle className="h-3.5 w-3.5" />
            <span>{pickingRandom ? "Picking..." : "Pick One"}</span>
          </button>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {progressCards.map((c) => {
            const pct = Math.min(100, (c.solved / c.denom) * 100);
            return (
              <div
                key={c.label}
                className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3.5 py-2.5"
              >
                <div className="flex items-baseline justify-between">
                  <span className={`text-xs font-semibold ${c.textColor}`}>
                    {c.label}
                  </span>
                  <span className="text-[11px] text-[var(--text-muted)]">{c.sub}</span>
                </div>
                <div className="mt-1 flex items-baseline gap-1 font-mono">
                  <span className="text-lg font-bold text-[var(--text-primary)]">
                    {c.solved}
                  </span>
                  <span className="text-xs text-[var(--text-muted)]">
                    / {c.displayDenom}
                  </span>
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

      {/* Domain & Architectural Topic Filter Pills */}
      {data && (
        <section className="mb-4 flex items-center gap-2 overflow-x-auto pb-1.5">
          <button
            type="button"
            onClick={() => {
              setDomain("");
              setTopic("");
            }}
            className={`shrink-0 cursor-pointer rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
              domain === "" && topic === ""
                ? "border-[#a855f7] bg-[#a855f7]/15 text-[#c084fc]"
                : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            }`}
          >
            All Domains
            <span className="ml-1.5 font-mono text-[11px] opacity-75">
              {available.Total ?? 0}
            </span>
          </button>

          {data.domains.map((d) => {
            const active = domain === d.name;
            return (
              <button
                key={`dom-${d.name}`}
                type="button"
                onClick={() => setDomain(active ? "" : d.name)}
                className={`shrink-0 cursor-pointer rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
                  active
                    ? DOMAIN_STYLES[d.name] ??
                      "border-[#a855f7] bg-[#a855f7]/15 text-[#c084fc]"
                    : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                }`}
              >
                {d.name}
                <span className="ml-1.5 font-mono text-[11px] opacity-75">
                  {d.count}
                </span>
              </button>
            );
          })}

          <div className="mx-1 h-4 w-px shrink-0 bg-[var(--border-default)]" />

          {data.topics.slice(0, 14).map((t) => {
            const active = topic === t.name;
            return (
              <button
                key={`top-${t.name}`}
                type="button"
                onClick={() => setTopic(active ? "" : t.name)}
                className={`shrink-0 cursor-pointer rounded-full border px-2.5 py-1 text-xs font-medium transition-colors ${
                  active
                    ? "border-[#a855f7] bg-[#a855f7]/15 text-[#c084fc]"
                    : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                }`}
              >
                {t.name}
                <span className="ml-1 font-mono text-[10px] opacity-70">{t.count}</span>
              </button>
            );
          })}
        </section>
      )}

      {/* Search & Filter Controls */}
      <section className="mb-4 flex flex-wrap items-center gap-2 sm:gap-2.5">
        <div className="relative w-full min-w-0 sm:min-w-[220px] sm:flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search system design prompts by #, title, domain, or pattern..."
            aria-label="Search system design questions"
            className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] py-2 pr-3 pl-9 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[#a855f7] focus:outline-none"
          />
        </div>

        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          aria-label="Filter by difficulty"
          className="cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:border-[#a855f7] focus:outline-none"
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
          className="cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:border-[#a855f7] focus:outline-none"
        >
          <option value="">Status</option>
          <option value="Todo">Todo</option>
          <option value="Solved">Solved</option>
          <option value="Attempted">Attempted</option>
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
          className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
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

      {/* System Design List: Mobile Cards (<md) + Desktop Table (md+) */}
      <section className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
        <div className="divide-y divide-[var(--border-default)] md:hidden">
          {loading && !data ? (
            <div className="py-10 text-center text-xs text-[var(--text-muted)]">
              Loading local System Design bank...
            </div>
          ) : data && data.problems.length === 0 ? (
            <div className="py-10 text-center text-xs text-[var(--text-muted)]">
              No System Design prompts match your current filters.
            </div>
          ) : (
            data?.problems.map((p) => (
              <div key={p.id} className="space-y-2 px-3.5 py-3">
                <div className="flex items-start justify-between gap-2">
                  <Link
                    to={`/system-design/${p.slug}`}
                    className="flex min-w-0 flex-1 items-start gap-2 text-sm font-semibold text-[var(--text-primary)]"
                  >
                    <span className="mt-0.5 shrink-0">
                      {p.status === "Solved" ? (
                        <CheckCircle2 className="h-4 w-4 text-[var(--accept)]" aria-label="Completed" />
                      ) : p.status === "Attempted" ? (
                        <CircleDot className="h-4 w-4 text-[var(--medium)]" aria-label="In progress" />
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
                <p className="line-clamp-2 pl-6 text-xs text-[var(--text-muted)]">
                  {p.summary}
                </p>
                <div className="flex flex-wrap items-center justify-between gap-2 pl-6">
                  <div className="flex flex-wrap items-center gap-1">
                    {p.domains.map((d) => (
                      <button
                        key={d}
                        type="button"
                        onClick={() => setDomain(domain === d ? "" : d)}
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                          DOMAIN_STYLES[d] ??
                          "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]"
                        }`}
                      >
                        {d}
                      </button>
                    ))}
                    {p.solved_languages.map((lang) => (
                      <LangMiniBadge key={lang} language={lang} />
                    ))}
                  </div>
                  <span className="font-mono text-[11px] text-[var(--text-muted)]">
                    Rubric {p.rubric_checked}/{p.rubric_total}
                  </span>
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
                <th className="py-3 px-3">Design Prompt</th>
                <th className="w-36 py-3 px-3">Domains</th>
                {showTags && <th className="py-3 px-3">Patterns</th>}
                <th className="w-28 py-3 px-3">4-Lang Lab</th>
                <th className="w-28 py-3 px-3">Rubric</th>
                <th className="w-24 py-3 pr-4 pl-3 text-right">Tier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-default)]">
              {loading && !data ? (
                <tr>
                  <td
                    colSpan={showTags ? 7 : 6}
                    className="py-12 text-center text-xs text-[var(--text-muted)]"
                  >
                    Loading local System Design bank...
                  </td>
                </tr>
              ) : data && data.problems.length === 0 ? (
                <tr>
                  <td
                    colSpan={showTags ? 7 : 6}
                    className="py-12 text-center text-xs text-[var(--text-muted)]"
                  >
                    No System Design prompts match your current filters.
                  </td>
                </tr>
              ) : (
                data?.problems.map((p, idx) => (
                  <tr
                    key={p.id}
                    onMouseEnter={() =>
                      activeProfile &&
                      api.prefetchSdProblemDetail(p.slug, activeProfile.id)
                    }
                    className={`transition-colors hover:bg-[var(--bg-surface-hover)] ${
                      idx % 2 === 1 ? "bg-[var(--bg-subtle)]/40" : ""
                    }`}
                  >
                    <td className="py-3 pr-2 pl-4 text-center">
                      {p.status === "Solved" ? (
                        <CheckCircle2
                          className="mx-auto h-4 w-4 text-[var(--accept)]"
                          aria-label="Completed"
                        />
                      ) : p.status === "Attempted" ? (
                        <CircleDot
                          className="mx-auto h-4 w-4 text-[var(--medium)]"
                          aria-label="In progress"
                        />
                      ) : (
                        <span className="inline-block h-4 w-4" aria-label="Todo" />
                      )}
                    </td>

                    <td className="py-3 px-3">
                      <div className="flex items-center gap-2">
                        <Link
                          to={`/system-design/${p.slug}`}
                          className="font-semibold text-[var(--text-primary)] transition-colors hover:text-[#c084fc]"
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
                      <p className="mt-0.5 line-clamp-1 text-xs text-[var(--text-muted)]">
                        {p.summary}
                      </p>
                    </td>

                    <td className="py-3 px-3">
                      <div className="flex flex-wrap gap-1">
                        {p.domains.map((d) => (
                          <button
                            key={d}
                            type="button"
                            onClick={() => setDomain(domain === d ? "" : d)}
                            className={`cursor-pointer rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                              DOMAIN_STYLES[d] ??
                              "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]"
                            }`}
                          >
                            {d}
                          </button>
                        ))}
                      </div>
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
                      {p.solved_languages.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {p.solved_languages.map((lang) => (
                            <LangMiniBadge key={lang} language={lang} />
                          ))}
                        </div>
                      ) : (
                        <span className="font-mono text-[11px] text-[var(--text-muted)]">
                          —
                        </span>
                      )}
                    </td>

                    <td className="py-3 px-3">
                      <div className="font-mono text-[11px]">
                        <span
                          className={
                            p.rubric_checked === p.rubric_total && p.rubric_total > 0
                              ? "font-semibold text-[var(--accept)]"
                              : p.rubric_checked > 0
                              ? "font-semibold text-[var(--medium)]"
                              : "text-[var(--text-muted)]"
                          }
                        >
                          {p.rubric_checked}/{p.rubric_total}
                        </span>
                        {p.readiness && (
                          <div className="text-[10px] text-[var(--text-muted)]">
                            {p.readiness}
                          </div>
                        )}
                      </div>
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

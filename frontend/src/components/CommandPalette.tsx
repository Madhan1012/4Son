import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  BarChart3,
  CheckCircle2,
  Code2,
  Database,
  Moon,
  Search,
  Shuffle,
  Sun,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import type { Difficulty, ProblemStatus } from "../types/api";
import { DifficultyBadge } from "./Badges";

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
}

interface UnifiedSearchItem {
  key: string;
  section: "DSA" | "SQL";
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: string;
  topics: string[];
  status: ProblemStatus;
  href: string;
}

export function CommandPalette({ open, onClose }: CommandPaletteProps) {
  const navigate = useNavigate();
  const { activeProfile, theme, toggleTheme } = useApp();
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<UnifiedSearchItem[]>([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open || !activeProfile) return;
    setQuery("");
    setSelectedIdx(0);
    window.setTimeout(() => inputRef.current?.focus(), 10);

    void Promise.all([
      api.getProblems({ profile_id: activeProfile.id }),
      api.getSqlProblems({ profile_id: activeProfile.id }),
    ])
      .then(([dsaRes, sqlRes]) => {
        const dsaItems: UnifiedSearchItem[] = dsaRes.problems.map((p) => ({
          key: `dsa-${p.id}`,
          section: "DSA",
          number: p.number,
          slug: p.slug,
          title: p.title,
          difficulty: p.difficulty,
          source: p.source,
          topics: p.topics,
          status: p.status,
          href: `/problems/${p.slug}`,
        }));
        const sqlItems: UnifiedSearchItem[] = sqlRes.problems.map((p) => ({
          key: `sql-${p.id}`,
          section: "SQL",
          number: p.number,
          slug: p.slug,
          title: p.title,
          difficulty: p.difficulty,
          source: p.source,
          topics: p.topics,
          status: p.status,
          href: `/sql/${p.slug}`,
        }));
        setItems([...dsaItems, ...sqlItems]);
      })
      .catch(() => {});
  }, [open, activeProfile]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items.slice(0, 12);
    return items
      .filter((p) => {
        const hay = `${p.section} ${p.number} ${p.title} ${p.slug} ${p.difficulty} ${p.source} ${p.topics.join(" ")}`.toLowerCase();
        return hay.includes(q);
      })
      .slice(0, 14);
  }, [items, query]);

  const actions = useMemo(
    () => [
      {
        id: "action-random-dsa",
        label: "Pick Random DSA Problem",
        icon: Shuffle,
        run: async () => {
          if (!activeProfile) return;
          const rnd = await api.getRandomProblem({ profile_id: activeProfile.id });
          navigate(`/problems/${rnd.slug}`);
        },
      },
      {
        id: "action-random-sql",
        label: "Pick Random SQL Problem",
        icon: Database,
        run: async () => {
          if (!activeProfile) return;
          const rnd = await api.getRandomSqlProblem({ profile_id: activeProfile.id });
          navigate(`/sql/${rnd.slug}`);
        },
      },
      {
        id: "action-problems",
        label: "Go to DSA Problem Bank",
        icon: Code2,
        run: () => navigate("/problems"),
      },
      {
        id: "action-sql",
        label: "Go to SQL Practice Bank",
        icon: Database,
        run: () => navigate("/sql"),
      },
      {
        id: "action-profile",
        label: "Go to Profile & Activity Heatmap",
        icon: BarChart3,
        run: () => navigate("/profile"),
      },
      {
        id: "action-theme",
        label: `Switch to ${theme === "dark" ? "Light" : "Dark"} Theme`,
        icon: theme === "dark" ? Sun : Moon,
        run: () => toggleTheme(),
      },
    ],
    [activeProfile, navigate, theme, toggleTheme]
  );

  const visibleActions = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return actions;
    return actions.filter((a) => a.label.toLowerCase().includes(q));
  }, [actions, query]);

  const totalItems = filtered.length + visibleActions.length;

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIdx((i) => (totalItems > 0 ? (i + 1) % totalItems : 0));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIdx((i) => (totalItems > 0 ? (i - 1 + totalItems) % totalItems : 0));
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (selectedIdx < filtered.length) {
          const prob = filtered[selectedIdx];
          if (prob) {
            navigate(prob.href);
            onClose();
          }
        } else {
          const act = visibleActions[selectedIdx - filtered.length];
          if (act) {
            void act.run();
            onClose();
          }
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, totalItems, selectedIdx, filtered, visibleActions, navigate, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/65 px-4 pt-[12vh] backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label="Quick Command Palette"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl overflow-hidden rounded-xl border border-[var(--border-strong)] bg-[var(--bg-surface)] shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 border-b border-[var(--border-default)] px-3.5 py-3">
          <Search className="h-4 w-4 text-[var(--text-muted)]" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIdx(0);
            }}
            placeholder="Jump to DSA or SQL problem (#, title, topic) or command..."
            className="flex-1 bg-transparent text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close command palette"
            className="cursor-pointer rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-[58vh] overflow-y-auto p-2">
          {filtered.length > 0 && (
            <div className="mb-2">
              <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Problems (DSA & SQL)
              </div>
              {filtered.map((p, idx) => {
                const active = idx === selectedIdx;
                return (
                  <button
                    key={p.key}
                    type="button"
                    onMouseEnter={() => {
                      setSelectedIdx(idx);
                      if (!activeProfile) return;
                      if (p.section === "SQL") {
                        api.prefetchSqlProblemDetail(p.slug, activeProfile.id);
                      } else {
                        api.prefetchProblemDetail(p.slug, activeProfile.id);
                      }
                    }}
                    onClick={() => {
                      navigate(p.href);
                      onClose();
                    }}
                    className={`flex w-full cursor-pointer items-center justify-between gap-3 rounded-lg px-2.5 py-2 text-left text-xs transition-colors ${
                      active
                        ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                        : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
                    }`}
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      {p.status === "Solved" ? (
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[var(--accept)]" />
                      ) : (
                        <span className="h-3.5 w-3.5 shrink-0" />
                      )}
                      <span
                        className={`shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                          p.section === "SQL"
                            ? "bg-[#38bdf8]/15 text-[#38bdf8]"
                            : "bg-[#ffa116]/15 text-[#ffa116]"
                        }`}
                      >
                        {p.section}
                      </span>
                      <span className="font-mono text-[11px] text-[var(--text-muted)]">
                        #{p.number}
                      </span>
                      <span className="truncate font-medium text-[var(--text-primary)]">
                        {p.title}
                      </span>
                    </div>
                    <DifficultyBadge difficulty={p.difficulty} compact />
                  </button>
                );
              })}
            </div>
          )}

          {visibleActions.length > 0 && (
            <div>
              <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Quick Actions
              </div>
              {visibleActions.map((act, i) => {
                const idx = filtered.length + i;
                const active = idx === selectedIdx;
                const Icon = act.icon;
                return (
                  <button
                    key={act.id}
                    type="button"
                    onMouseEnter={() => setSelectedIdx(idx)}
                    onClick={() => {
                      void act.run();
                      onClose();
                    }}
                    className={`flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs transition-colors ${
                      active
                        ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                        : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5 text-[#ffa116]" />
                    <span>{act.label}</span>
                  </button>
                );
              })}
            </div>
          )}

          {totalItems === 0 && (
            <div className="py-8 text-center text-xs text-[var(--text-muted)]">
              No matching problems or commands.
            </div>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-[var(--border-default)] bg-[var(--bg-subtle)] px-3.5 py-2 text-[11px] text-[var(--text-muted)]">
          <span>↑↓ Navigate · ↵ Open · Esc Close</span>
          <span className="font-mono">Ctrl+K</span>
        </div>
      </div>
    </div>
  );
}

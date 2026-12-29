import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  Brain,
  CalendarClock,
  CheckCircle2,
  Code2,
  Database,
  EyeOff,
  Flame,
  GitBranch,
  GraduationCap,
  Loader2,
  Network,
  Play,
  Search,
  Sparkles,
  Target,
  Terminal,
  Timer,
  Trophy,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import type {
  LearningTrack,
  MockDifficultyMix,
  MockSelectionMode,
  MockSessionSummaryItem,
  ReviewQueueResponse,
  SrsCard,
  WeakTopicStatus,
  WeakTopicsResponse,
} from "../types/api";
import { DifficultyBadge } from "../components/Badges";
import { useToast } from "../components/Toast";

type StudyTab = "review" | "mock" | "weak";

const TRACK_META: Record<
  LearningTrack,
  { label: string; color: string; bg: string; Icon: typeof Code2 }
> = {
  dsa: { label: "DSA", color: "#ffa116", bg: "rgba(255,161,22,0.14)", Icon: Code2 },
  sql: { label: "SQL", color: "#38bdf8", bg: "rgba(56,189,248,0.14)", Icon: Database },
  bash: { label: "Bash", color: "#22c55e", bg: "rgba(34,197,94,0.14)", Icon: Terminal },
  git: { label: "Git", color: "#f97316", bg: "rgba(249,115,22,0.14)", Icon: GitBranch },
  sd: { label: "SD", color: "#a855f7", bg: "rgba(168,85,247,0.14)", Icon: Network },
};

const TRACK_FILTER_OPTIONS: { id: LearningTrack | "all"; label: string }[] = [
  { id: "all", label: "All Tracks" },
  { id: "dsa", label: "DSA" },
  { id: "sql", label: "SQL" },
  { id: "bash", label: "Bash" },
  { id: "git", label: "Git" },
  { id: "sd", label: "SD" },
];

function formatDurationCompact(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  if (m >= 60) {
    const h = Math.floor(m / 60);
    const remM = m % 60;
    return `${h}h ${remM}m`;
  }
  return `${m}m ${String(s).padStart(2, "0")}s`;
}

function TrackChip({ track }: { track: LearningTrack }) {
  const meta = TRACK_META[track];
  return (
    <span
      className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold"
      style={{ color: meta.color, backgroundColor: meta.bg }}
    >
      {meta.label}
    </span>
  );
}

function WeakStatusBadge({ status }: { status: WeakTopicStatus }) {
  const styles: Record<WeakTopicStatus, string> = {
    "Needs Work": "border-[var(--hard)]/40 bg-[var(--hard)]/14 text-[var(--hard)]",
    Rusty: "border-[#ffa116]/40 bg-[#ffa116]/14 text-[#ffa116]",
    Strong: "border-[var(--accept)]/40 bg-[var(--accept)]/14 text-[var(--accept)]",
    Unexplored: "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-muted)]",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold ${styles[status]}`}
    >
      {status}
    </span>
  );
}

export function StudyHubPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { activeProfile } = useApp();
  const { notify } = useToast();

  const initialTab = (() => {
    const raw = searchParams.get("tab");
    if (raw === "mock" || raw === "weak" || raw === "review") return raw;
    return "review";
  })();

  const [tab, setTab] = useState<StudyTab>(initialTab);
  const [trackFilter, setTrackFilter] = useState<LearningTrack | "all">("all");

  // Review queue state
  const [reviewData, setReviewData] = useState<ReviewQueueResponse | null>(null);
  const [loadingReviews, setLoadingReviews] = useState(true);
  const [ratingKey, setRatingKey] = useState<string | null>(null);
  const [showUpcoming, setShowUpcoming] = useState(false);

  // Weak topics state
  const [weakData, setWeakData] = useState<WeakTopicsResponse | null>(null);
  const [loadingWeak, setLoadingWeak] = useState(true);
  const [weakStatusFilter, setWeakStatusFilter] = useState<WeakTopicStatus | "All">("All");
  const [weakSearch, setWeakSearch] = useState("");

  // Mock tests state
  const [mockSessions, setMockSessions] = useState<MockSessionSummaryItem[]>([]);
  const [loadingMocks, setLoadingMocks] = useState(true);
  const [startingMock, setStartingMock] = useState(false);

  // Custom mock builder state
  const [dsaCount, setDsaCount] = useState(2);
  const [sqlCount, setSqlCount] = useState(2);
  const [durationMin, setDurationMin] = useState(60);
  const [difficultyMix, setDifficultyMix] = useState<MockDifficultyMix>("balanced");
  const [selectionMode, setSelectionMode] = useState<MockSelectionMode>("smart");

  const switchTab = (next: StudyTab) => {
    setTab(next);
    setSearchParams({ tab: next }, { replace: true });
  };

  useEffect(() => {
    const raw = searchParams.get("tab");
    if (raw === "review" || raw === "mock" || raw === "weak") {
      setTab(raw);
    }
  }, [searchParams]);

  const loadReviews = useCallback(async () => {
    if (!activeProfile) return;
    setLoadingReviews(true);
    try {
      const res = await api.getReviewQueue({
        profile_id: activeProfile.id,
        track: trackFilter,
      });
      setReviewData(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load review queue", "error");
    } finally {
      setLoadingReviews(false);
    }
  }, [activeProfile, trackFilter, notify]);

  const loadWeakTopics = useCallback(async () => {
    if (!activeProfile) return;
    setLoadingWeak(true);
    try {
      const res = await api.getWeakTopics({
        profile_id: activeProfile.id,
        track: trackFilter,
      });
      setWeakData(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load weak topics", "error");
    } finally {
      setLoadingWeak(false);
    }
  }, [activeProfile, trackFilter, notify]);

  const loadMocks = useCallback(async () => {
    if (!activeProfile) return;
    setLoadingMocks(true);
    try {
      const res = await api.getMockSessions({ profile_id: activeProfile.id });
      setMockSessions(res.sessions);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load mock tests", "error");
    } finally {
      setLoadingMocks(false);
    }
  }, [activeProfile, notify]);

  useEffect(() => {
    void loadReviews();
  }, [loadReviews]);

  useEffect(() => {
    void loadWeakTopics();
  }, [loadWeakTopics]);

  useEffect(() => {
    void loadMocks();
  }, [loadMocks]);

  const handleRateCard = async (card: SrsCard, quality: 1 | 3 | 4 | 5) => {
    if (!activeProfile) return;
    const key = `${card.track}-${card.problem_id}`;
    setRatingKey(key);
    try {
      const res = await api.rateReviewCard({
        profile_id: activeProfile.id,
        track: card.track,
        problem_id: card.problem_id,
        quality,
      });
      const nextDays = Number(res.card.interval_days ?? 1);
      notify(`Scheduled "${card.title}" in ${nextDays}d`, "success");
      await loadReviews();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not record rating", "error");
    } finally {
      setRatingKey(null);
    }
  };

  const handleSuspendCard = async (card: SrsCard) => {
    if (!activeProfile) return;
    const key = `${card.track}-${card.problem_id}`;
    setRatingKey(key);
    try {
      await api.suspendReviewCard({
        profile_id: activeProfile.id,
        track: card.track,
        problem_id: card.problem_id,
        suspended: true,
      });
      notify(`Paused reviews for "${card.title}"`, "info");
      await loadReviews();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not pause card", "error");
    } finally {
      setRatingKey(null);
    }
  };

  const handleStartMock = async (opts?: {
    title?: string;
    dsa_count?: number;
    sql_count?: number;
    duration_min?: number;
    difficulty_mix?: MockDifficultyMix;
    selection_mode?: MockSelectionMode;
    focus_topics?: string[];
  }) => {
    if (!activeProfile) return;
    const dCount = opts?.dsa_count ?? dsaCount;
    const sCount = opts?.sql_count ?? sqlCount;
    if (dCount + sCount < 1) {
      notify("Include at least 1 DSA or SQL question.", "error");
      return;
    }
    setStartingMock(true);
    try {
      const session = await api.createMockSession({
        profile_id: activeProfile.id,
        title: opts?.title,
        dsa_count: dCount,
        sql_count: sCount,
        duration_min: opts?.duration_min ?? durationMin,
        difficulty_mix: opts?.difficulty_mix ?? difficultyMix,
        selection_mode: opts?.selection_mode ?? selectionMode,
        focus_topics: opts?.focus_topics,
      });
      navigate(`/study/mock/${session.id}`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not start mock test", "error");
    } finally {
      setStartingMock(false);
    }
  };

  const filteredWeakTopics = useMemo(() => {
    if (!weakData) return [];
    const q = weakSearch.trim().toLowerCase();
    return weakData.topics.filter((t) => {
      if (weakStatusFilter !== "All" && t.status !== weakStatusFilter) return false;
      if (q && !t.topic.toLowerCase().includes(q) && !t.track.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [weakData, weakStatusFilter, weakSearch]);

  const activeMocks = useMemo(
    () => mockSessions.filter((s) => s.status === "in_progress"),
    [mockSessions]
  );

  return (
    <main className="mx-auto max-w-[1380px] space-y-4 px-3 py-4 sm:space-y-5 sm:px-4 sm:py-6">
      {/* Study Hub Header */}
      <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <GraduationCap className="h-5 w-5 text-[#14b8a6]" />
              <h1 className="text-lg font-bold tracking-tight text-[var(--text-primary)] sm:text-xl">
                Study Studio
              </h1>
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Spaced repetition from your submission history, timed DSA + SQL mocks, and weak-topic diagnostics.
            </p>
          </div>

          <button
            type="button"
            disabled={startingMock}
            onClick={() =>
              void handleStartMock({
                title: "Standard Mixed Mock (2 DSA + 2 SQL)",
                dsa_count: 2,
                sql_count: 2,
                duration_min: 60,
                difficulty_mix: "balanced",
                selection_mode: "smart",
              })
            }
            className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#14b8a6] px-3.5 py-2 text-xs font-semibold text-[#06201d] transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {startingMock ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Timer className="h-3.5 w-3.5" />
            )}
            <span>Quick 60m DSA+SQL Mock</span>
          </button>
        </div>

        {/* Main 3-Tab Switcher (380px safe) */}
        <div
          className="mt-4 grid grid-cols-3 gap-1.5 rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-1"
          role="tablist"
          aria-label="Study tools"
        >
          {(
            [
              {
                id: "review",
                label: "Spaced Review",
                shortLabel: "Review",
                Icon: Brain,
                badge: reviewData?.summary.due_now ?? 0,
              },
              {
                id: "mock",
                label: "Timed Mock",
                shortLabel: "Mock",
                Icon: Timer,
                badge: activeMocks.length,
              },
              {
                id: "weak",
                label: "Weak Topics",
                shortLabel: "Weak",
                Icon: Target,
                badge: weakData?.summary.needs_work_count ?? 0,
              },
            ] as const
          ).map(({ id, label, shortLabel, Icon, badge }) => {
            const active = tab === id;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => switchTab(id)}
                className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-xs font-semibold transition-colors ${
                  active
                    ? "bg-[var(--bg-surface)] text-[#14b8a6] shadow-xs"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="hidden sm:inline">{label}</span>
                <span className="sm:hidden">{shortLabel}</span>
                {badge > 0 && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] leading-none ${
                      active
                        ? "bg-[#14b8a6]/18 text-[#14b8a6]"
                        : "bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)]"
                    }`}
                  >
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </section>

      {/* =================================================================== */}
      {/* TAB 1: SPACED REPETITION QUEUE                                      */}
      {/* =================================================================== */}
      {tab === "review" && (
        <div className="space-y-4">
          {/* Summary KPI Grid */}
          <section className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 sm:gap-3">
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">Due Today</div>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="font-mono text-2xl font-bold text-[#14b8a6]">
                  {reviewData?.summary.due_now ?? 0}
                </span>
                {(reviewData?.summary.overdue ?? 0) > 0 && (
                  <span className="text-[11px] font-semibold text-[var(--hard)]">
                    {reviewData?.summary.overdue} overdue
                  </span>
                )}
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">Due This Week</div>
              <div className="mt-1 font-mono text-2xl font-bold text-[var(--text-primary)]">
                {reviewData?.summary.due_this_week ?? 0}
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">Struggling</div>
              <div className="mt-1 font-mono text-2xl font-bold text-[#ffa116]">
                {reviewData?.summary.struggling ?? 0}
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">
                Mastered (21d+)
              </div>
              <div className="mt-1 font-mono text-2xl font-bold text-[var(--accept)]">
                {reviewData?.summary.mastered ?? 0}
              </div>
            </div>
          </section>

          {/* Track Filter Bar */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-0.5">
              {TRACK_FILTER_OPTIONS.map((opt) => {
                const active = trackFilter === opt.id;
                const dueForTrack =
                  opt.id === "all"
                    ? reviewData?.summary.due_now ?? 0
                    : reviewData?.summary.by_track_due[opt.id] ?? 0;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setTrackFilter(opt.id)}
                    className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                      active
                        ? "border-[#14b8a6]/60 bg-[#14b8a6]/15 text-[#14b8a6]"
                        : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    <span>{opt.label}</span>
                    {dueForTrack > 0 && (
                      <span className="font-mono text-[10px] opacity-80">{dueForTrack}</span>
                    )}
                  </button>
                );
              })}
            </div>

            {(reviewData?.upcoming_cards.length ?? 0) > 0 && (
              <button
                type="button"
                onClick={() => setShowUpcoming((v) => !v)}
                className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                <CalendarClock className="h-3.5 w-3.5" />
                <span>
                  {showUpcoming
                    ? "Hide Upcoming"
                    : `Upcoming (${reviewData?.upcoming_cards.length ?? 0})`}
                </span>
              </button>
            )}
          </div>

          {/* Due Cards List */}
          {loadingReviews && !reviewData ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-[var(--text-muted)]">
              <Loader2 className="h-4 w-4 animate-spin text-[#14b8a6]" />
              <span>Syncing spaced repetition schedule...</span>
            </div>
          ) : !reviewData || reviewData.due_cards.length === 0 ? (
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-8 text-center">
              <CheckCircle2 className="mx-auto h-8 w-8 text-[var(--accept)]" />
              <h2 className="mt-3 text-sm font-bold text-[var(--text-primary)]">
                {reviewData && reviewData.summary.total_tracked > 0
                  ? "All caught up for today!"
                  : "No review cards tracked yet"}
              </h2>
              <p className="mx-auto mt-1.5 max-w-md text-xs text-[var(--text-secondary)]">
                {reviewData && reviewData.summary.total_tracked > 0
                  ? `You have ${reviewData.summary.total_tracked} problems scheduled across future dates. Submit new solutions or toggle Upcoming to review early.`
                  : "Submit solutions in DSA, SQL, Bash, Git, or System Design and 4Son will automatically schedule spaced reviews based on your verdicts and struggle count."}
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                <Link
                  to="/problems"
                  className="rounded-lg bg-[#ffa116] px-3.5 py-1.5 text-xs font-semibold text-[#1a1a1a]"
                >
                  Practice DSA
                </Link>
                <Link
                  to="/sql"
                  className="rounded-lg border border-[#38bdf8]/40 bg-[#38bdf8]/15 px-3.5 py-1.5 text-xs font-semibold text-[#38bdf8]"
                >
                  Practice SQL
                </Link>
              </div>
            </div>
          ) : (
            <div className="space-y-2.5">
              {reviewData.due_cards.map((card) => {
                const key = `${card.track}-${card.problem_id}`;
                const busy = ratingKey === key;
                const unresolved = card.last_verdict !== "Accepted";
                return (
                  <article
                    key={key}
                    className={`rounded-xl border bg-[var(--bg-surface)] p-3.5 sm:p-4 ${
                      unresolved
                        ? "border-[var(--hard)]/35"
                        : card.days_overdue > 0
                        ? "border-[#ffa116]/35"
                        : "border-[var(--border-default)]"
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2.5">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <TrackChip track={card.track} />
                          <DifficultyBadge difficulty={card.difficulty} />
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              unresolved
                                ? "bg-[var(--hard)]/14 text-[var(--hard)]"
                                : card.days_overdue > 0
                                ? "bg-[#ffa116]/14 text-[#ffa116]"
                                : "bg-[#14b8a6]/14 text-[#14b8a6]"
                            }`}
                          >
                            {card.reason}
                          </span>
                        </div>

                        <Link
                          to={card.href}
                          className="mt-1.5 block text-sm font-semibold text-[var(--text-primary)] hover:text-[#14b8a6]"
                        >
                          <span className="mr-1.5 font-mono text-xs text-[var(--text-muted)]">
                            #{card.number}
                          </span>
                          {card.title}
                        </Link>

                        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[var(--text-muted)]">
                          <span>
                            {card.accepted_attempts}/{card.total_attempts} accepted
                          </span>
                          <span>Rep #{card.repetitions}</span>
                          <span>Interval {card.interval_days}d</span>
                          {card.lapses > 0 && (
                            <span className="text-[#ffa116]">
                              {card.lapses} {card.lapses === 1 ? "lapse" : "lapses"}
                            </span>
                          )}
                          {card.topics.slice(0, 3).map((tp) => (
                            <span
                              key={tp}
                              className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--text-secondary)]"
                            >
                              {tp}
                            </span>
                          ))}
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5">
                        <Link
                          to={card.href}
                          className="flex items-center gap-1 rounded-lg bg-[#14b8a6] px-3 py-1.5 text-xs font-semibold text-[#06201d] hover:opacity-90"
                        >
                          <Play className="h-3 w-3 fill-current" />
                          <span>Practice</span>
                        </Link>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleSuspendCard(card)}
                          title="Pause spaced repetition for this problem"
                          aria-label={`Pause reviews for ${card.title}`}
                          className="cursor-pointer rounded-lg border border-[var(--border-default)] p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:opacity-40"
                        >
                          <EyeOff className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* Quick Recall Self-Rating Buttons */}
                    <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-[var(--border-default)]/70 pt-2.5">
                      <span className="mr-1 text-[10px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                        Quick rate:
                      </span>
                      {(
                        [
                          { q: 1 as const, label: "Again (1d)", cls: "border-[var(--hard)]/40 text-[var(--hard)] hover:bg-[var(--hard)]/12" },
                          { q: 3 as const, label: "Hard", cls: "border-[#ffa116]/40 text-[#ffa116] hover:bg-[#ffa116]/12" },
                          { q: 4 as const, label: "Good", cls: "border-[#14b8a6]/40 text-[#14b8a6] hover:bg-[#14b8a6]/12" },
                          { q: 5 as const, label: "Easy", cls: "border-[var(--accept)]/40 text-[var(--accept)] hover:bg-[var(--accept)]/12" },
                        ]
                      ).map((btn) => (
                        <button
                          key={btn.q}
                          type="button"
                          disabled={busy}
                          onClick={() => void handleRateCard(card, btn.q)}
                          className={`cursor-pointer rounded-md border bg-[var(--bg-subtle)] px-2.5 py-1 text-[11px] font-semibold transition-colors disabled:opacity-40 ${btn.cls}`}
                        >
                          {btn.label}
                        </button>
                      ))}
                    </div>
                  </article>
                );
              })}
            </div>
          )}

          {/* Upcoming Schedule */}
          {showUpcoming && reviewData && reviewData.upcoming_cards.length > 0 && (
            <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4">
              <h2 className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                <CalendarClock className="h-3.5 w-3.5 text-[#14b8a6]" />
                Upcoming Reviews
              </h2>
              <div className="divide-y divide-[var(--border-default)]/70">
                {reviewData.upcoming_cards.map((card) => (
                  <div
                    key={`up-${card.track}-${card.problem_id}`}
                    className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <TrackChip track={card.track} />
                      <Link
                        to={card.href}
                        className="truncate font-medium text-[var(--text-primary)] hover:text-[#14b8a6]"
                      >
                        #{card.number} {card.title}
                      </Link>
                      <DifficultyBadge difficulty={card.difficulty} />
                    </div>
                    <div className="flex items-center gap-2 font-mono text-[11px] text-[var(--text-muted)]">
                      <span>Due {card.due_date}</span>
                      <span>·</span>
                      <span>{card.interval_days}d</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* =================================================================== */}
      {/* TAB 2: TIMED MOCK TESTS (DSA + SQL)                                 */}
      {/* =================================================================== */}
      {tab === "mock" && (
        <div className="space-y-4">
          {/* Active Mock Banner if any */}
          {activeMocks.length > 0 && (
            <section className="rounded-xl border border-[#ffa116]/45 bg-[#ffa116]/10 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <Flame className="h-5 w-5 text-[#ffa116]" />
                  <div>
                    <h2 className="text-xs font-bold text-[#ffa116]">
                      Mock Test In Progress
                    </h2>
                    <p className="text-xs text-[var(--text-primary)]">
                      {activeMocks[0].title} · {activeMocks[0].solved_count}/
                      {activeMocks[0].total_questions} solved ·{" "}
                      <span className="font-mono font-semibold">
                        {formatDurationCompact(activeMocks[0].remaining_sec)} left
                      </span>
                    </p>
                  </div>
                </div>
                <Link
                  to={`/study/mock/${activeMocks[0].id}`}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#ffa116] px-3.5 py-2 text-xs font-semibold text-[#1a1a1a]"
                >
                  <span>Resume Mock</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </section>
          )}

          {/* Quick-Start Interview Presets */}
          <section className="grid gap-3 sm:grid-cols-3">
            {[
              {
                title: "Quick Sprint",
                subtitle: "1 DSA + 1 SQL · 30 min",
                desc: "Fast mixed warm-up on a phone or laptop.",
                dsa: 1,
                sql: 1,
                min: 30,
                accent: "#38bdf8",
              },
              {
                title: "Standard Interview",
                subtitle: "2 DSA + 2 SQL · 60 min",
                desc: "Realistic full-stack / backend technical screen.",
                dsa: 2,
                sql: 2,
                min: 60,
                accent: "#14b8a6",
              },
              {
                title: "Full Loop",
                subtitle: "3 DSA + 2 SQL · 90 min",
                desc: "Endurance assessment across Easy, Medium & Hard.",
                dsa: 3,
                sql: 2,
                min: 90,
                accent: "#ffa116",
              },
            ].map((preset) => (
              <div
                key={preset.title}
                className="flex flex-col justify-between rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-[var(--text-primary)]">
                      {preset.title}
                    </h3>
                    <span
                      className="rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold"
                      style={{
                        color: preset.accent,
                        backgroundColor: `${preset.accent}20`,
                      }}
                    >
                      {preset.min}m
                    </span>
                  </div>
                  <div className="mt-1 font-mono text-xs text-[var(--text-secondary)]">
                    {preset.subtitle}
                  </div>
                  <p className="mt-1.5 text-xs text-[var(--text-muted)]">{preset.desc}</p>
                </div>

                <button
                  type="button"
                  disabled={startingMock}
                  onClick={() =>
                    void handleStartMock({
                      title: `${preset.title} (${preset.dsa} DSA + ${preset.sql} SQL)`,
                      dsa_count: preset.dsa,
                      sql_count: preset.sql,
                      duration_min: preset.min,
                      difficulty_mix: "balanced",
                      selection_mode: "smart",
                    })
                  }
                  className="mt-4 flex w-full cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-subtle)] py-2 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[#14b8a6] hover:text-[#14b8a6] disabled:opacity-50"
                >
                  <Play className="h-3.5 w-3.5 fill-current" />
                  <span>Start {preset.title}</span>
                </button>
              </div>
            ))}
          </section>

          {/* Custom Timed Mock Builder */}
          <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 sm:p-5">
            <h2 className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              <Sparkles className="h-3.5 w-3.5 text-[#14b8a6]" />
              Custom Timed Mock Builder
            </h2>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              <label className="space-y-1 text-xs">
                <span className="block font-medium text-[var(--text-secondary)]">
                  DSA Questions
                </span>
                <select
                  value={dsaCount}
                  onChange={(e) => setDsaCount(Number(e.target.value))}
                  className="w-full cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-2 text-xs text-[var(--text-primary)]"
                >
                  {[0, 1, 2, 3, 4].map((n) => (
                    <option key={n} value={n}>
                      {n} DSA
                    </option>
                  ))}
                </select>
              </label>

              <label className="space-y-1 text-xs">
                <span className="block font-medium text-[var(--text-secondary)]">
                  SQL Questions
                </span>
                <select
                  value={sqlCount}
                  onChange={(e) => setSqlCount(Number(e.target.value))}
                  className="w-full cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-2 text-xs text-[var(--text-primary)]"
                >
                  {[0, 1, 2, 3, 4].map((n) => (
                    <option key={n} value={n}>
                      {n} SQL
                    </option>
                  ))}
                </select>
              </label>

              <label className="space-y-1 text-xs">
                <span className="block font-medium text-[var(--text-secondary)]">
                  Time Limit
                </span>
                <select
                  value={durationMin}
                  onChange={(e) => setDurationMin(Number(e.target.value))}
                  className="w-full cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-2 text-xs text-[var(--text-primary)]"
                >
                  {[15, 30, 45, 60, 75, 90, 120].map((m) => (
                    <option key={m} value={m}>
                      {m} minutes
                    </option>
                  ))}
                </select>
              </label>

              <label className="space-y-1 text-xs">
                <span className="block font-medium text-[var(--text-secondary)]">
                  Difficulty
                </span>
                <select
                  value={difficultyMix}
                  onChange={(e) => setDifficultyMix(e.target.value as MockDifficultyMix)}
                  className="w-full cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-2 text-xs text-[var(--text-primary)]"
                >
                  <option value="balanced">Balanced</option>
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                  <option value="any">Any Mix</option>
                </select>
              </label>

              <label className="col-span-2 space-y-1 text-xs sm:col-span-1">
                <span className="block font-medium text-[var(--text-secondary)]">
                  Question Picker
                </span>
                <select
                  value={selectionMode}
                  onChange={(e) => setSelectionMode(e.target.value as MockSelectionMode)}
                  className="w-full cursor-pointer rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-2 text-xs text-[var(--text-primary)]"
                >
                  <option value="smart">Smart Mix</option>
                  <option value="weak_topics">Weak Topics</option>
                  <option value="due_review">Due Reviews</option>
                  <option value="unsolved">Unsolved Only</option>
                  <option value="random">Random</option>
                </select>
              </label>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] text-[var(--text-muted)]">
                All mock submissions run in the local sandbox and also update your streak &amp; spaced repetition schedule.
              </span>
              <button
                type="button"
                disabled={startingMock || dsaCount + sqlCount < 1}
                onClick={() => void handleStartMock()}
                className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#14b8a6] px-4 py-2 text-xs font-semibold text-[#06201d] hover:opacity-90 disabled:opacity-50"
              >
                {startingMock ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Timer className="h-3.5 w-3.5" />
                )}
                <span>Start Custom Mock</span>
              </button>
            </div>
          </section>

          {/* Past Mock History */}
          <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 sm:p-5">
            <h2 className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              <Trophy className="h-3.5 w-3.5 text-[#ffa116]" />
              Mock Test History
            </h2>

            {loadingMocks ? (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-[var(--text-muted)]">
                <Loader2 className="h-4 w-4 animate-spin text-[#14b8a6]" />
                <span>Loading mock sessions...</span>
              </div>
            ) : mockSessions.length === 0 ? (
              <p className="py-8 text-center text-xs text-[var(--text-muted)]">
                No mock tests taken yet. Pick a preset above to run your first timed DSA + SQL session.
              </p>
            ) : (
              <div className="space-y-2">
                {mockSessions.map((ms) => {
                  const isLive = ms.status === "in_progress";
                  return (
                    <Link
                      key={ms.id}
                      to={`/study/mock/${ms.id}`}
                      className="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3.5 py-3 transition-colors hover:border-[#14b8a6]/50 hover:bg-[var(--bg-surface-hover)]"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-semibold text-[var(--text-primary)]">
                            {ms.title}
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              isLive
                                ? "bg-[#ffa116]/18 text-[#ffa116]"
                                : "bg-[var(--accept)]/14 text-[var(--accept)]"
                            }`}
                          >
                            {isLive ? "In Progress" : "Completed"}
                          </span>
                        </div>
                        <div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-[11px] text-[var(--text-muted)]">
                          <span>{ms.started_at}</span>
                          <span>·</span>
                          <span className="text-[#ffa116]">
                            DSA {ms.dsa_solved}/{ms.dsa_count}
                          </span>
                          <span className="text-[#38bdf8]">
                            SQL {ms.sql_solved}/{ms.sql_count}
                          </span>
                          <span>·</span>
                          <span>
                            {isLive
                              ? `${formatDurationCompact(ms.remaining_sec)} left`
                              : formatDurationCompact(ms.elapsed_sec)}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center gap-3">
                        <div className="text-right">
                          <div className="font-mono text-sm font-bold text-[var(--text-primary)]">
                            {ms.solved_count}/{ms.total_questions}
                          </div>
                          <div className="font-mono text-[10px] text-[var(--text-muted)]">
                            {ms.score_pct}% score
                          </div>
                        </div>
                        <ArrowRight className="h-4 w-4 text-[var(--text-muted)]" />
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      )}

      {/* =================================================================== */}
      {/* TAB 3: WEAK-TOPICS VIEW                                             */}
      {/* =================================================================== */}
      {tab === "weak" && (
        <div className="space-y-4">
          {/* Weak Topics Summary KPIs */}
          <section className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 sm:gap-3">
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">Needs Work</div>
              <div className="mt-1 font-mono text-2xl font-bold text-[var(--hard)]">
                {weakData?.summary.needs_work_count ?? 0}
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">Rusty Topics</div>
              <div className="mt-1 font-mono text-2xl font-bold text-[#ffa116]">
                {weakData?.summary.rusty_count ?? 0}
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">
                Overall Acceptance
              </div>
              <div className="mt-1 font-mono text-2xl font-bold text-[var(--text-primary)]">
                {weakData?.summary.overall_acceptance_rate !== null &&
                weakData?.summary.overall_acceptance_rate !== undefined
                  ? `${weakData.summary.overall_acceptance_rate}%`
                  : "—"}
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3.5">
              <div className="text-[11px] font-medium text-[var(--text-muted)]">Top Priority</div>
              <div className="mt-1 truncate text-sm font-bold text-[var(--text-primary)]">
                {weakData?.summary.weakest_topic?.topic ?? "—"}
              </div>
              {weakData?.summary.weakest_topic && (
                <div className="mt-0.5 text-[10px] text-[var(--text-muted)]">
                  {TRACK_META[weakData.summary.weakest_topic.track].label} ·{" "}
                  {weakData.summary.weakest_topic.status}
                </div>
              )}
            </div>
          </section>

          {/* Filters */}
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-0.5">
              {TRACK_FILTER_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setTrackFilter(opt.id)}
                  className={`shrink-0 cursor-pointer rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    trackFilter === opt.id
                      ? "border-[#14b8a6]/60 bg-[#14b8a6]/15 text-[#14b8a6]"
                      : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {(["All", "Needs Work", "Rusty", "Unexplored", "Strong"] as const).map(
                (st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setWeakStatusFilter(st)}
                    className={`cursor-pointer rounded-md border px-2 py-1 text-[11px] font-medium ${
                      weakStatusFilter === st
                        ? "border-[#14b8a6]/60 bg-[#14b8a6]/15 text-[#14b8a6]"
                        : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]"
                    }`}
                  >
                    {st}
                  </button>
                )
              )}
            </div>
          </div>

          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="text"
              value={weakSearch}
              onChange={(e) => setWeakSearch(e.target.value)}
              placeholder="Filter topics (e.g. Dynamic Programming, Window Functions, Rebase)..."
              className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] py-2 pr-3 pl-9 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[#14b8a6] focus:outline-none"
            />
          </div>

          {/* Topic Diagnostics Grid */}
          {loadingWeak && !weakData ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-[var(--text-muted)]">
              <Loader2 className="h-4 w-4 animate-spin text-[#14b8a6]" />
              <span>Analyzing topic performance...</span>
            </div>
          ) : filteredWeakTopics.length === 0 ? (
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-8 text-center text-xs text-[var(--text-muted)]">
              No topics match your current filter.
            </div>
          ) : (
            <div className="grid gap-3 lg:grid-cols-2">
              {filteredWeakTopics.map((item) => {
                const canMock = item.track === "dsa" || item.track === "sql";
                const barColor =
                  item.status === "Needs Work"
                    ? "var(--hard)"
                    : item.status === "Rusty"
                    ? "#ffa116"
                    : item.status === "Strong"
                    ? "var(--accept)"
                    : "var(--text-muted)";
                return (
                  <article
                    key={`${item.track}-${item.topic}`}
                    className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <TrackChip track={item.track} />
                          <h3 className="truncate text-sm font-bold text-[var(--text-primary)]">
                            {item.topic}
                          </h3>
                          <WeakStatusBadge status={item.status} />
                        </div>

                        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] text-[var(--text-muted)]">
                          <span>
                            Solved {item.solved_problems}/{item.total_problems} ({item.solve_rate}%)
                          </span>
                          <span>
                            Acc:{" "}
                            {item.acceptance_rate !== null
                              ? `${item.acceptance_rate}%`
                              : "—"}
                          </span>
                          {item.failed_only_problems > 0 && (
                            <span className="text-[var(--hard)]">
                              {item.failed_only_problems} unresolved
                            </span>
                          )}
                          {item.due_review_count > 0 && (
                            <span className="text-[#ffa116]">
                              {item.due_review_count} due
                            </span>
                          )}
                        </div>
                      </div>

                      {canMock && (
                        <button
                          type="button"
                          disabled={startingMock}
                          onClick={() =>
                            void handleStartMock({
                              title: `${item.topic} Drill (${item.track.toUpperCase()})`,
                              dsa_count: item.track === "dsa" ? 2 : 0,
                              sql_count: item.track === "sql" ? 2 : 0,
                              duration_min: 30,
                              difficulty_mix: "any",
                              selection_mode: "weak_topics",
                              focus_topics: [item.topic],
                            })
                          }
                          className="flex shrink-0 cursor-pointer items-center gap-1 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-subtle)] px-2.5 py-1 text-[11px] font-semibold text-[var(--text-primary)] hover:border-[#14b8a6] hover:text-[#14b8a6] disabled:opacity-40"
                        >
                          <Timer className="h-3 w-3" />
                          <span>Drill</span>
                        </button>
                      )}
                    </div>

                    {/* Progress / Weakness Meter */}
                    <div className="mt-3">
                      <div className="mb-1 flex items-center justify-between text-[10px] text-[var(--text-muted)]">
                        <span>Mastery coverage</span>
                        <span className="font-mono">
                          {item.status === "Unexplored"
                            ? "Not started"
                            : `Weakness ${item.weakness_score}/100`}
                        </span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                        <div
                          className="h-full rounded-full transition-all"
                          style={{
                            width: `${Math.max(4, item.solve_rate)}%`,
                            backgroundColor: barColor,
                          }}
                        />
                      </div>
                    </div>

                    {/* Recommended Practice Problems */}
                    {item.recommended_problems.length > 0 && (
                      <div className="mt-3 space-y-1.5 border-t border-[var(--border-default)]/70 pt-2.5">
                        <div className="text-[10px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                          Recommended next
                        </div>
                        {item.recommended_problems.map((rec) => (
                          <Link
                            key={`${rec.track}-${rec.problem_id}`}
                            to={rec.href}
                            className="flex items-center justify-between gap-2 rounded-lg bg-[var(--bg-subtle)] px-2.5 py-1.5 text-xs transition-colors hover:bg-[var(--bg-surface-hover)]"
                          >
                            <div className="flex min-w-0 items-center gap-1.5">
                              <span className="font-mono text-[10px] text-[var(--text-muted)]">
                                #{rec.number}
                              </span>
                              <span className="truncate font-medium text-[var(--text-primary)]">
                                {rec.title}
                              </span>
                            </div>
                            <div className="flex shrink-0 items-center gap-1.5">
                              <span
                                className={`hidden text-[10px] sm:inline ${
                                  rec.reason === "Unresolved failure"
                                    ? "text-[var(--hard)]"
                                    : rec.reason === "Due for review"
                                    ? "text-[#ffa116]"
                                    : "text-[var(--text-muted)]"
                                }`}
                              >
                                {rec.reason}
                              </span>
                              <DifficultyBadge difficulty={rec.difficulty} />
                            </div>
                          </Link>
                        ))}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </div>
      )}
    </main>
  );
}

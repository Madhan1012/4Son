import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Editor, { type OnMount } from "@monaco-editor/react";
import type { editor as MonacoEditor } from "monaco-editor";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  CloudUpload,
  Code,
  Code2,
  Database,
  ExternalLink,
  Flag,
  KeyRound,
  Loader2,
  Play,
  Target,
  Timer,
  Trophy,
  XCircle,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api, LANGUAGE_META } from "../lib/api";
import { initOfflineMonaco } from "../lib/monaco";
import { useIsMobile } from "../lib/useMediaQuery";
import type {
  Language,
  MockDsaProblemPayload,
  MockSessionDetail,
  MockSessionItem,
  MockSqlProblemPayload,
  RunResponse,
  SqlRunResponse,
  SqlSubmitResponse,
  SubmitResponse,
} from "../types/api";
import { DifficultyBadge, VerdictText } from "../components/Badges";
import {
  ConsolePanel,
  type ConsoleResult,
  type EditableCase,
} from "../components/ConsolePanel";
import {
  SqlConsolePanel,
  type EditableSqlCase,
  type SqlConsoleResult,
} from "../components/SqlConsolePanel";
import { MobileCodeToolbar } from "../components/MobileCodeToolbar";
import { useToast } from "../components/Toast";

initOfflineMonaco();

const LANGUAGES: Language[] = ["python", "c", "rust", "java"];

function formatCountdown(sec: number): string {
  const safe = Math.max(0, Math.floor(sec));
  const h = Math.floor(safe / 3600);
  const m = Math.floor((safe % 3600) / 60);
  const s = safe % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export function MockTestPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const { theme, toolchains, refreshProfiles } = useApp();
  const { notify } = useToast();
  const isMobile = useIsMobile();

  const [session, setSession] = useState<MockSessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [activeIdx, setActiveIdx] = useState(0);
  const [remainingSec, setRemainingSec] = useState(0);
  const [finishing, setFinishing] = useState(false);
  const [executing, setExecuting] = useState<"run" | "submit" | null>(null);

  // Per-item code, language, cases, results, and time spent
  const [codeByItem, setCodeByItem] = useState<Record<number, string>>({});
  const [langByItem, setLangByItem] = useState<Record<number, Language>>({});
  const [timeByItem, setTimeByItem] = useState<Record<number, number>>({});
  const [dsaCasesByItem, setDsaCasesByItem] = useState<Record<number, EditableCase[]>>({});
  const [sqlCasesByItem, setSqlCasesByItem] = useState<Record<number, EditableSqlCase[]>>({});
  const [dsaResultByItem, setDsaResultByItem] = useState<Record<number, ConsoleResult>>({});
  const [sqlResultByItem, setSqlResultByItem] = useState<Record<number, SqlConsoleResult>>({});
  const [consoleTab, setConsoleTab] = useState<"testcase" | "result">("testcase");
  const [showDdl, setShowDdl] = useState(false);
  const [mobileTab, setMobileTab] = useState<"question" | "editor" | "results">("question");
  const [expandedCodeIds, setExpandedCodeIds] = useState<Record<number, boolean>>({});

  const editorRef = useRef<MonacoEditor.IStandaloneCodeEditor | null>(null);
  const saveTimerRef = useRef<number | null>(null);
  const runActionRef = useRef<() => void>(() => {});
  const submitActionRef = useRef<() => void>(() => {});
  const autoFinishedRef = useRef(false);

  const numericId = Number(sessionId);

  const hydrateSessionState = useCallback((detail: MockSessionDetail) => {
    setSession(detail);
    setRemainingSec(detail.remaining_sec);

    const codes: Record<number, string> = {};
    const langs: Record<number, Language> = {};
    const times: Record<number, number> = {};
    const dsaCases: Record<number, EditableCase[]> = {};
    const sqlCases: Record<number, EditableSqlCase[]> = {};

    for (const it of detail.items) {
      codes[it.id] = it.code;
      times[it.id] = it.time_spent_sec;
      if (it.track === "dsa") {
        langs[it.id] = it.language ?? "python";
        const prob = it.problem as MockDsaProblemPayload;
        dsaCases[it.id] = prob.sample_cases.map((sc, i) => ({
          id: `mock-dsa-${it.id}-${sc.id}`,
          label: `Case ${i + 1}`,
          input_data: sc.input_data,
          expected_output: sc.expected_output,
          isCustom: false,
        }));
      } else {
        const prob = it.problem as MockSqlProblemPayload;
        sqlCases[it.id] = prob.sample_cases.map((sc, i) => ({
          id: `mock-sql-${it.id}-${sc.id}`,
          case_name: sc.case_name || `Case ${i + 1}`,
          seed_sql: sc.seed_sql,
          input_tables: sc.input_tables,
          expected_columns: sc.expected_columns,
          expected_rows: sc.expected_rows,
          isCustom: false,
        }));
      }
    }

    setCodeByItem(codes);
    setLangByItem(langs);
    setTimeByItem(times);
    setDsaCasesByItem(dsaCases);
    setSqlCasesByItem(sqlCases);
  }, []);

  useEffect(() => {
    if (!Number.isFinite(numericId) || numericId <= 0) {
      setLoadError("Invalid mock session ID.");
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    autoFinishedRef.current = false;

    void (async () => {
      try {
        const detail = await api.getMockSession(numericId);
        if (!cancelled) hydrateSessionState(detail);
      } catch (err) {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Could not load mock test.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [numericId, hydrateSessionState]);

  const activeItem: MockSessionItem | null = useMemo(() => {
    if (!session || session.items.length === 0) return null;
    return session.items[Math.min(activeIdx, session.items.length - 1)] ?? null;
  }, [session, activeIdx]);

  const handleFinish = useCallback(
    async (silent = false) => {
      if (!session || finishing || session.status !== "in_progress") return;
      setFinishing(true);
      try {
        // Flush active draft before finalizing
        if (activeItem) {
          await api
            .saveMockItemDraft(session.id, activeItem.id, {
              code: codeByItem[activeItem.id] ?? activeItem.code,
              language:
                activeItem.track === "dsa"
                  ? langByItem[activeItem.id] ?? activeItem.language ?? "python"
                  : null,
              time_spent_sec: timeByItem[activeItem.id] ?? activeItem.time_spent_sec,
            })
            .catch(() => {});
        }
        const finished = await api.finishMockSession(session.id);
        setSession(finished);
        setRemainingSec(0);
        if (!silent) {
          notify(
            `Mock complete: ${finished.solved_count}/${finished.total_questions} solved (${finished.score_pct}%)`,
            "success"
          );
        }
      } catch (err) {
        notify(err instanceof Error ? err.message : "Could not finish mock test", "error");
      } finally {
        setFinishing(false);
      }
    },
    [session, finishing, activeItem, codeByItem, langByItem, timeByItem, notify]
  );

  // Live countdown + per-question time spent tracker
  useEffect(() => {
    if (!session || session.status !== "in_progress") return;
    const id = window.setInterval(() => {
      setRemainingSec((prev) => {
        if (prev <= 1) {
          if (!autoFinishedRef.current) {
            autoFinishedRef.current = true;
            void handleFinish(false);
          }
          return 0;
        }
        return prev - 1;
      });
      if (activeItem) {
        setTimeByItem((prev) => ({
          ...prev,
          [activeItem.id]: (prev[activeItem.id] ?? activeItem.time_spent_sec) + 1,
        }));
      }
    }, 1000);
    return () => window.clearInterval(id);
  }, [session?.id, session?.status, activeItem?.id, handleFinish]);

  useEffect(() => {
    return () => {
      if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current);
    };
  }, []);

  const scheduleDraftSave = useCallback(
    (item: MockSessionItem, nextCode: string, nextLang?: Language) => {
      if (!session || session.status !== "in_progress") return;
      if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = window.setTimeout(() => {
        void api
          .saveMockItemDraft(session.id, item.id, {
            code: nextCode,
            language:
              item.track === "dsa"
                ? nextLang ?? langByItem[item.id] ?? item.language ?? "python"
                : null,
            time_spent_sec: timeByItem[item.id] ?? item.time_spent_sec,
          })
          .catch(() => {});
      }, 900);
    },
    [session, langByItem, timeByItem]
  );

  const handleCodeChange = (val: string | undefined) => {
    if (!activeItem) return;
    const next = val ?? "";
    setCodeByItem((prev) => ({ ...prev, [activeItem.id]: next }));
    scheduleDraftSave(activeItem, next);
  };

  const handleLanguageChange = (nextLang: Language) => {
    if (!activeItem || activeItem.track !== "dsa") return;
    const prob = activeItem.problem as MockDsaProblemPayload;
    const starter = prob.templates[nextLang]?.starter_code ?? "";
    setLangByItem((prev) => ({ ...prev, [activeItem.id]: nextLang }));
    setCodeByItem((prev) => ({ ...prev, [activeItem.id]: starter }));
    scheduleDraftSave(activeItem, starter, nextLang);
  };

  const handleRun = useCallback(async () => {
    if (!session || !activeItem || executing) return;
    setExecuting("run");
    setConsoleTab("result");
    if (isMobile) setMobileTab("results");

    const currentCode = codeByItem[activeItem.id] ?? activeItem.code;
    const currentLang =
      activeItem.track === "dsa"
        ? langByItem[activeItem.id] ?? activeItem.language ?? "python"
        : null;

    try {
      const payload =
        activeItem.track === "dsa"
          ? {
              code: currentCode,
              language: currentLang,
              custom_cases: (dsaCasesByItem[activeItem.id] ?? []).map((c) => ({
                input_data: c.input_data,
                expected_output: c.expected_output,
              })),
            }
          : {
              code: currentCode,
              custom_sql_cases: (sqlCasesByItem[activeItem.id] ?? []).map((c) => ({
                case_name: c.case_name,
                seed_sql: c.seed_sql,
                expected_columns: c.expected_columns,
                expected_rows: c.expected_rows,
              })),
            };

      const res = await api.runMockItem(session.id, activeItem.id, payload);
      if (res.track === "dsa") {
        setDsaResultByItem((prev) => ({
          ...prev,
          [activeItem.id]: { kind: "run", data: res as RunResponse },
        }));
      } else {
        setSqlResultByItem((prev) => ({
          ...prev,
          [activeItem.id]: { kind: "run", data: res as SqlRunResponse },
        }));
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Execution failed";
      if (activeItem.track === "dsa") {
        setDsaResultByItem((prev) => ({
          ...prev,
          [activeItem.id]: { kind: "error", message: msg },
        }));
      } else {
        setSqlResultByItem((prev) => ({
          ...prev,
          [activeItem.id]: { kind: "error", message: msg },
        }));
      }
      notify(msg, "error");
    } finally {
      setExecuting(null);
    }
  }, [session, activeItem, executing, isMobile, codeByItem, langByItem, dsaCasesByItem, sqlCasesByItem, notify]);

  const handleSubmit = useCallback(async () => {
    if (!session || !activeItem || executing || session.status !== "in_progress") return;
    setExecuting("submit");
    setConsoleTab("result");
    if (isMobile) setMobileTab("results");

    const currentCode = codeByItem[activeItem.id] ?? activeItem.code;
    const currentLang =
      activeItem.track === "dsa"
        ? langByItem[activeItem.id] ?? activeItem.language ?? "python"
        : null;

    try {
      const res = await api.submitMockItem(session.id, activeItem.id, {
        code: currentCode,
        language: currentLang,
        time_spent_sec: timeByItem[activeItem.id] ?? activeItem.time_spent_sec,
      });

      if (res.track === "dsa") {
        setDsaResultByItem((prev) => ({
          ...prev,
          [activeItem.id]: { kind: "submit", data: res as unknown as SubmitResponse },
        }));
      } else {
        setSqlResultByItem((prev) => ({
          ...prev,
          [activeItem.id]: { kind: "submit", data: res as unknown as SqlSubmitResponse },
        }));
      }

      // Update live item + session counters
      setSession((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          status: res.session_metrics.status,
          solved_count: res.session_metrics.solved_count,
          score_pct: res.session_metrics.score_pct,
          remaining_sec: res.session_metrics.remaining_sec,
          items: prev.items.map((it) =>
            it.id === activeItem.id
              ? {
                  ...it,
                  code: currentCode,
                  language: currentLang,
                  attempts: res.item_attempts,
                  best_status: res.item_best_status,
                  passed_cases: Math.max(it.passed_cases, res.passed_cases),
                  total_cases: res.total_cases,
                  runtime_ms: res.runtime_ms,
                }
              : it
          ),
        };
      });

      if (res.status === "Accepted") {
        notify(`Q${activeItem.order_index + 1} Accepted!`, "success");
        void refreshProfiles();
      } else {
        notify(`Q${activeItem.order_index + 1}: ${res.status}`, "error");
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Submission failed";
      notify(msg, "error");
      // Refresh session in case timer expired on server
      void api.getMockSession(session.id).then(setSession).catch(() => {});
    } finally {
      setExecuting(null);
    }
  }, [session, activeItem, executing, isMobile, codeByItem, langByItem, timeByItem, notify, refreshProfiles]);

  runActionRef.current = () => {
    void handleRun();
  };
  submitActionRef.current = () => {
    void handleSubmit();
  };

  const handleEditorMount: OnMount = (editor, monacoInstance) => {
    editorRef.current = editor;
    editor.addCommand(
      monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.Quote,
      () => runActionRef.current()
    );
    editor.addCommand(
      monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.Enter,
      () => submitActionRef.current()
    );
  };

  if (loading) {
    return (
      <div className="flex h-[calc(100dvh-var(--header-h))] items-center justify-center gap-2 text-xs text-[var(--text-muted)]">
        <Loader2 className="h-4 w-4 animate-spin text-[#14b8a6]" />
        <span>Loading timed mock test...</span>
      </div>
    );
  }

  if (loadError || !session) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <p className="mb-4 text-sm text-[var(--hard)]">
          {loadError ?? "Mock test session not found."}
        </p>
        <Link
          to="/study?tab=mock"
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#14b8a6] px-4 py-2 text-xs font-semibold text-[#06201d]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Study Studio
        </Link>
      </div>
    );
  }

  // =========================================================================
  // COMPLETED RESULT SUMMARY SCREEN
  // =========================================================================
  if (session.status !== "in_progress") {
    const s = session.summary;
    const dsaTrack = s.by_track.dsa;
    const sqlTrack = s.by_track.sql;

    return (
      <main className="mx-auto max-w-[1100px] space-y-4 px-3 py-4 sm:space-y-5 sm:px-4 sm:py-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link
            to="/study?tab=mock"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Study Studio</span>
          </Link>
          <span className="font-mono text-[11px] text-[var(--text-muted)]">
            {session.started_at}
          </span>
        </div>

        {/* Hero Result Banner */}
        <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <Trophy className="h-5 w-5 text-[#ffa116]" />
                <span className="rounded-full bg-[var(--accept)]/15 px-2.5 py-0.5 text-[11px] font-semibold text-[var(--accept)]">
                  Mock Complete
                </span>
              </div>
              <h1 className="mt-2 text-lg font-bold text-[var(--text-primary)] sm:text-2xl">
                {session.title}
              </h1>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Finished in{" "}
                <span className="font-mono font-semibold text-[var(--text-primary)]">
                  {formatCountdown(s.elapsed_sec)}
                </span>{" "}
                of {formatCountdown(s.duration_sec)} · {s.total_attempts} total submissions
              </p>
            </div>

            <div className="flex items-center gap-4">
              <div className="text-right">
                <div className="font-mono text-3xl font-extrabold text-[#14b8a6]">
                  {s.score_pct}%
                </div>
                <div className="text-[11px] text-[var(--text-muted)]">Weighted Score</div>
              </div>
              <div className="h-10 w-px bg-[var(--border-default)]" />
              <div className="text-right">
                <div className="font-mono text-2xl font-bold text-[var(--text-primary)]">
                  {s.solved_count}/{s.total_questions}
                </div>
                <div className="text-[11px] text-[var(--text-muted)]">Solved</div>
              </div>
            </div>
          </div>

          {/* Track Breakdown Cards */}
          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-[#ffa116]/30 bg-[#ffa116]/8 p-3.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#ffa116]">
                <Code2 className="h-3.5 w-3.5" />
                DSA Track
              </div>
              <div className="mt-1.5 font-mono text-xl font-bold text-[var(--text-primary)]">
                {dsaTrack.solved} / {dsaTrack.total}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-[var(--text-muted)]">
                {dsaTrack.passed_cases}/{dsaTrack.total_cases} test cases passed
              </div>
            </div>

            <div className="rounded-xl border border-[#38bdf8]/30 bg-[#38bdf8]/8 p-3.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#38bdf8]">
                <Database className="h-3.5 w-3.5" />
                SQL Track
              </div>
              <div className="mt-1.5 font-mono text-xl font-bold text-[var(--text-primary)]">
                {sqlTrack.solved} / {sqlTrack.total}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-[var(--text-muted)]">
                {sqlTrack.passed_cases}/{sqlTrack.total_cases} test cases passed
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-secondary)]">
                <Clock className="h-3.5 w-3.5 text-[#14b8a6]" />
                Case Pass Rate
              </div>
              <div className="mt-1.5 font-mono text-xl font-bold text-[var(--text-primary)]">
                {s.case_pass_rate}%
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-[var(--text-muted)]">
                {s.passed_cases}/{s.total_cases} total test cases
              </div>
            </div>
          </div>
        </section>

        {/* Per-Question Breakdown */}
        <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 sm:p-5">
          <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
            Question-by-Question Breakdown
          </h2>

          <div className="space-y-2.5">
            {session.items.map((it) => {
              const solved = it.best_status === "Accepted";
              const openCode = Boolean(expandedCodeIds[it.id]);
              return (
                <div
                  key={it.id}
                  className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)]"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2.5 p-3.5">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono text-xs font-bold text-[var(--text-muted)]">
                          Q{it.order_index + 1}
                        </span>
                        <span
                          className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                            it.track === "dsa"
                              ? "bg-[#ffa116]/15 text-[#ffa116]"
                              : "bg-[#38bdf8]/15 text-[#38bdf8]"
                          }`}
                        >
                          {it.track.toUpperCase()}
                        </span>
                        <DifficultyBadge difficulty={it.problem.difficulty} />
                        {solved ? (
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--accept)]">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Accepted
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--hard)]">
                            <XCircle className="h-3.5 w-3.5" />
                            {it.best_status}
                          </span>
                        )}
                      </div>

                      <div className="mt-1 text-sm font-semibold text-[var(--text-primary)]">
                        #{it.problem.number} {it.problem.title}
                      </div>

                      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] text-[var(--text-muted)]">
                        <span>
                          {it.passed_cases}/{it.total_cases} cases
                        </span>
                        <span>
                          {it.attempts} {it.attempts === 1 ? "attempt" : "attempts"}
                        </span>
                        <span>Time: {formatCountdown(it.time_spent_sec)}</span>
                        {it.runtime_ms !== null && <span>{it.runtime_ms} ms</span>}
                        {it.language && <span>{LANGUAGE_META[it.language].label}</span>}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedCodeIds((prev) => ({
                            ...prev,
                            [it.id]: !prev[it.id],
                          }))
                        }
                        className="flex cursor-pointer items-center gap-1 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      >
                        <Code className="h-3.5 w-3.5" />
                        <span>{openCode ? "Hide" : "Code"}</span>
                        {openCode ? (
                          <ChevronUp className="h-3 w-3" />
                        ) : (
                          <ChevronDown className="h-3 w-3" />
                        )}
                      </button>

                      <Link
                        to={it.problem.href}
                        className="flex items-center gap-1 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 py-1.5 text-xs font-semibold text-[var(--text-primary)] hover:border-[#14b8a6] hover:text-[#14b8a6]"
                      >
                        <span>Review</span>
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    </div>
                  </div>

                  {openCode && (
                    <pre className="max-h-72 overflow-auto border-t border-[var(--border-default)] bg-[var(--bg-code)] p-3.5 font-mono text-xs text-[var(--text-primary)]">
                      {it.code || "(empty)"}
                    </pre>
                  )}
                </div>
              );
            })}
          </div>
        </section>

        {/* Topics Covered in this Mock */}
        {s.topics.length > 0 && (
          <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 sm:p-5">
            <h2 className="mb-2.5 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Topics Tested
            </h2>
            <div className="flex flex-wrap gap-2">
              {s.topics.map((t) => {
                const allOk = t.solved >= t.total;
                return (
                  <span
                    key={`${t.track}-${t.topic}`}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                      allOk
                        ? "border-[var(--accept)]/35 bg-[var(--accept)]/10 text-[var(--accept)]"
                        : "border-[var(--hard)]/35 bg-[var(--hard)]/10 text-[var(--hard)]"
                    }`}
                  >
                    <span className="font-mono text-[10px] uppercase opacity-75">
                      {t.track}
                    </span>
                    <span>{t.topic}</span>
                    <span className="font-mono text-[10px]">
                      {t.solved}/{t.total}
                    </span>
                  </span>
                );
              })}
            </div>
          </section>
        )}

        {/* Next Actions */}
        <div className="flex flex-wrap items-center justify-end gap-2 pb-4">
          <button
            type="button"
            onClick={() => navigate("/study?tab=weak")}
            className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3.5 py-2 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)]"
          >
            <Target className="h-3.5 w-3.5 text-[#14b8a6]" />
            <span>View Weak Topics</span>
          </button>
          <button
            type="button"
            onClick={() => navigate("/study?tab=mock")}
            className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#14b8a6] px-4 py-2 text-xs font-semibold text-[#06201d] hover:opacity-90"
          >
            <Timer className="h-3.5 w-3.5" />
            <span>Start Another Mock</span>
          </button>
        </div>
      </main>
    );
  }

  // =========================================================================
  // LIVE TIMED MOCK RUNNER (DESKTOP SPLIT PANE + 380PX MOBILE TABS)
  // =========================================================================
  if (!activeItem) return null;

  const isDsa = activeItem.track === "dsa";
  const currentLang: Language = isDsa
    ? langByItem[activeItem.id] ?? activeItem.language ?? "python"
    : "python";
  const currentCode = codeByItem[activeItem.id] ?? activeItem.code;
  const activeToolchainReady = isDsa
    ? toolchains
      ? toolchains[currentLang]?.available
      : true
    : true;
  const urgentTimer = remainingSec <= 60;
  const warnTimer = remainingSec > 60 && remainingSec <= 300;

  const questionPanel = (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
      <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex items-center gap-2 text-xs font-semibold">
          <span
            className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
              isDsa
                ? "bg-[#ffa116]/15 text-[#ffa116]"
                : "bg-[#38bdf8]/15 text-[#38bdf8]"
            }`}
          >
            Q{activeItem.order_index + 1} · {activeItem.track.toUpperCase()}
          </span>
          <DifficultyBadge difficulty={activeItem.problem.difficulty} />
        </div>
        {activeItem.best_status !== "Unattempted" && (
          <span className="text-xs">
            <VerdictText verdict={activeItem.best_status as "Accepted"} />
          </span>
        )}
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-3.5 sm:p-5">
        <div>
          <h1 className="text-lg font-bold text-[var(--text-primary)] sm:text-xl">
            <span className="mr-2 font-mono text-base text-[var(--text-muted)]">
              {activeItem.problem.number}.
            </span>
            {activeItem.problem.title}
          </h1>
          <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
            <span className="font-mono">
              {activeItem.total_cases} cases · {activeItem.problem.time_limit_ms}ms
            </span>
            {!isDsa && (
              <span className="rounded border border-[#38bdf8]/30 bg-[#38bdf8]/10 px-1.5 py-0.5 font-mono text-[10px] text-[#38bdf8]">
                {(activeItem.problem as MockSqlProblemPayload).order_sensitive
                  ? "Order Sensitive"
                  : "Any Order"}
              </span>
            )}
          </div>
        </div>

        {/* SQL Table Schema Cards */}
        {!isDsa && (
          <div className="space-y-2 border-t border-[var(--border-default)] pt-3">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                <Database className="h-3.5 w-3.5 text-[#38bdf8]" />
                Table Schema
              </span>
              <button
                type="button"
                onClick={() => setShowDdl((v) => !v)}
                className="cursor-pointer rounded px-2 py-0.5 text-[11px] text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
              >
                {showDdl ? "Visual Cards" : "Raw DDL"}
              </button>
            </div>
            {showDdl ? (
              <pre className="overflow-x-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-3 font-mono text-xs text-[var(--text-primary)]">
                {(activeItem.problem as MockSqlProblemPayload).schema_sql}
              </pre>
            ) : (
              <div className="grid gap-2 sm:grid-cols-2">
                {(activeItem.problem as MockSqlProblemPayload).schema_meta.map((tbl) => (
                  <div
                    key={tbl.table}
                    className="overflow-hidden rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)]"
                  >
                    <div className="border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-2.5 py-1 font-mono text-xs font-bold text-[#38bdf8]">
                      {tbl.table}
                    </div>
                    <table className="w-full border-collapse font-mono text-[11px]">
                      <tbody className="divide-y divide-[var(--border-default)]/60">
                        {tbl.columns.map((col) => (
                          <tr key={col.name}>
                            <td className="px-2.5 py-1 text-[var(--text-primary)]">
                              <span className="inline-flex items-center gap-1">
                                {col.pk && <KeyRound className="h-3 w-3 text-[#ffc01e]" />}
                                {col.name}
                              </span>
                            </td>
                            <td className="px-2.5 py-1 text-right text-[var(--text-muted)]">
                              {col.type}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Problem Statement */}
        <div className="problem-prose border-t border-[var(--border-default)] pt-3">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {activeItem.problem.description_md}
          </ReactMarkdown>
        </div>

        {/* Examples */}
        {activeItem.problem.examples.length > 0 && (
          <div className="space-y-2.5">
            {activeItem.problem.examples.map((ex, i) => (
              <div
                key={i}
                className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
              >
                <div className="mb-1.5 text-xs font-semibold text-[var(--text-primary)]">
                  Example {i + 1}
                </div>
                <div className="space-y-1.5 border-l-2 border-[var(--border-strong)] pl-2.5 font-mono text-xs">
                  <div>
                    <span className="font-sans text-[10px] font-semibold uppercase text-[var(--text-muted)]">
                      Input:
                    </span>
                    <pre className="mt-0.5 whitespace-pre-wrap text-[var(--text-primary)]">
                      {ex.input}
                    </pre>
                  </div>
                  <div>
                    <span className="font-sans text-[10px] font-semibold uppercase text-[var(--text-muted)]">
                      Output:
                    </span>
                    <pre className="mt-0.5 whitespace-pre-wrap text-[var(--accept)]">
                      {ex.output}
                    </pre>
                  </div>
                  {ex.explanation && (
                    <div className="font-sans text-xs text-[var(--text-secondary)]">
                      <span className="font-semibold text-[var(--text-muted)]">
                        Explanation:{" "}
                      </span>
                      {ex.explanation}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* DSA Constraints */}
        {isDsa && (activeItem.problem as MockDsaProblemPayload).constraints_md && (
          <div className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3">
            <div className="mb-1.5 text-xs font-semibold text-[var(--text-primary)]">
              Constraints
            </div>
            <div className="problem-prose text-xs">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {(activeItem.problem as MockDsaProblemPayload).constraints_md}
              </ReactMarkdown>
            </div>
          </div>
        )}
      </div>
    </div>
  );

  const editorPanel = (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
      <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex items-center gap-2">
          {isDsa ? (
            <select
              value={currentLang}
              onChange={(e) => handleLanguageChange(e.target.value as Language)}
              aria-label="Programming language"
              className="cursor-pointer rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-semibold text-[var(--text-primary)]"
            >
              {LANGUAGES.map((lang) => (
                <option key={lang} value={lang}>
                  {LANGUAGE_META[lang].label}
                </option>
              ))}
            </select>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-md border border-[#38bdf8]/35 bg-[#38bdf8]/12 px-2.5 py-1 text-xs font-semibold text-[#38bdf8]">
              <Database className="h-3.5 w-3.5" />
              SQL (SQLite)
            </span>
          )}
        </div>

        <span className="font-mono text-[11px] text-[var(--text-muted)]">
          Attempts: {activeItem.attempts}
        </span>
      </div>

      <div className="min-h-0 flex-1">
        <Editor
          height="100%"
          language={isDsa ? LANGUAGE_META[currentLang].monacoId : "sql"}
          theme={theme === "oled" ? "4son-oled" : theme === "dark" ? "4son-dark" : "4son-light"}
          value={currentCode}
          onChange={handleCodeChange}
          onMount={handleEditorMount}
          options={{
            fontSize: isMobile ? 13 : 14,
            fontFamily:
              '"JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: isDsa ? (currentLang === "python" ? 4 : 2) : 2,
            insertSpaces: true,
            wordWrap: isMobile || !isDsa ? "on" : "off",
            lineNumbersMinChars: isMobile ? 3 : 5,
            glyphMargin: !isMobile,
            folding: !isMobile,
            lineDecorationsWidth: isMobile ? 4 : 10,
            overviewRulerLanes: isMobile ? 0 : 2,
            padding: { top: 10, bottom: 10 },
            renderLineHighlight: "line",
            smoothScrolling: true,
          }}
        />
      </div>

      {isMobile && (
        <MobileCodeToolbar
          editorRef={editorRef}
          mode={isDsa ? "code" : "sql"}
          tabSize={isDsa ? (currentLang === "python" ? 4 : 2) : 2}
          onRun={() => void handleRun()}
          onSubmit={() => void handleSubmit()}
          executing={executing}
          disabled={!activeToolchainReady}
          accentColor={isDsa ? "#ffa116" : "#38bdf8"}
        />
      )}
    </div>
  );

  const resultsPanel = (
    <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
      {isDsa ? (
        <ConsolePanel
          activeTab={consoleTab}
          onTabChange={setConsoleTab}
          cases={dsaCasesByItem[activeItem.id] ?? []}
          onCasesChange={(next) =>
            setDsaCasesByItem((prev) => ({ ...prev, [activeItem.id]: next }))
          }
          result={dsaResultByItem[activeItem.id] ?? null}
          executing={executing}
          onAddFailedCaseToCustom={(input, expected) => {
            setDsaCasesByItem((prev) => ({
              ...prev,
              [activeItem.id]: [
                ...(prev[activeItem.id] ?? []),
                {
                  id: `mock-fail-${Date.now()}`,
                  label: "Failed Case",
                  input_data: input,
                  expected_output: expected,
                  isCustom: true,
                },
              ],
            }));
            setConsoleTab("testcase");
          }}
        />
      ) : (
        <SqlConsolePanel
          activeTab={consoleTab}
          onTabChange={setConsoleTab}
          cases={sqlCasesByItem[activeItem.id] ?? []}
          onCasesChange={(next) =>
            setSqlCasesByItem((prev) => ({ ...prev, [activeItem.id]: next }))
          }
          result={sqlResultByItem[activeItem.id] ?? null}
          executing={executing}
          orderSensitive={(activeItem.problem as MockSqlProblemPayload).order_sensitive}
          onAddFailedCaseToCustom={(fc) => {
            setSqlCasesByItem((prev) => ({
              ...prev,
              [activeItem.id]: [
                ...(prev[activeItem.id] ?? []),
                {
                  id: `mock-sql-fail-${Date.now()}`,
                  case_name: fc.case_name || "Failed Case",
                  seed_sql: fc.seed_sql,
                  input_tables: fc.input_tables,
                  expected_columns: fc.expected_columns,
                  expected_rows: fc.expected_rows,
                  isCustom: true,
                },
              ],
            }));
            setConsoleTab("testcase");
          }}
        />
      )}
    </div>
  );

  const activeResult = isDsa
    ? dsaResultByItem[activeItem.id] ?? null
    : sqlResultByItem[activeItem.id] ?? null;

  return (
    <div className="flex h-[calc(100dvh-var(--header-h))] flex-col overflow-hidden bg-[var(--bg-canvas)]">
      {/* Sticky Mock Top Bar */}
      <div className="flex h-11 shrink-0 items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 sm:px-3">
        <div className="flex min-w-0 items-center gap-2">
          <Link
            to="/study?tab=mock"
            className="flex shrink-0 items-center gap-1 rounded-md px-1.5 py-1 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Study</span>
          </Link>

          <div
            className={`flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-1 font-mono text-xs font-bold ${
              urgentTimer
                ? "animate-pulse border-[var(--hard)]/50 bg-[var(--hard)]/15 text-[var(--hard)]"
                : warnTimer
                ? "border-[#ffa116]/50 bg-[#ffa116]/15 text-[#ffa116]"
                : "border-[#14b8a6]/40 bg-[#14b8a6]/12 text-[#14b8a6]"
            }`}
            aria-label="Time remaining"
          >
            <Timer className="h-3.5 w-3.5" />
            <span>{formatCountdown(remainingSec)}</span>
          </div>

          <span className="hidden truncate text-xs font-medium text-[var(--text-secondary)] lg:inline">
            {session.title} · {session.solved_count}/{session.total_questions} solved
          </span>
        </div>

        {/* Desktop Run/Submit + Finish */}
        <div className="flex items-center gap-1.5 sm:gap-2">
          {!isMobile && (
            <>
              <button
                type="button"
                onClick={() => void handleRun()}
                disabled={executing !== null || !activeToolchainReady}
                className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-50"
              >
                {executing === "run" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-[#14b8a6]" />
                ) : (
                  <Play className="h-3.5 w-3.5 fill-current text-[var(--text-secondary)]" />
                )}
                <span>Run</span>
              </button>

              <button
                type="button"
                onClick={() => void handleSubmit()}
                disabled={executing !== null || !activeToolchainReady}
                className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#2cbb5d] px-3 py-1.5 text-xs font-semibold text-[#0d1f13] hover:opacity-90 disabled:opacity-50"
              >
                {executing === "submit" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <CloudUpload className="h-3.5 w-3.5" />
                )}
                <span>Submit</span>
              </button>
            </>
          )}

          <button
            type="button"
            disabled={finishing}
            onClick={() => void handleFinish(false)}
            className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--hard)]/45 bg-[var(--hard)]/14 px-2.5 py-1.5 text-xs font-semibold text-[var(--hard)] hover:bg-[var(--hard)]/22 disabled:opacity-50"
          >
            {finishing ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Flag className="h-3.5 w-3.5" />
            )}
            <span>Finish</span>
          </button>
        </div>
      </div>

      {/* Question Switcher Strip */}
      <div className="no-scrollbar flex shrink-0 items-center gap-1.5 overflow-x-auto border-b border-[var(--border-default)] bg-[var(--bg-surface)] px-2.5 py-1.5">
        {session.items.map((it, idx) => {
          const active = idx === activeIdx;
          const solved = it.best_status === "Accepted";
          const tried = it.attempts > 0 && !solved;
          return (
            <button
              key={it.id}
              type="button"
              onClick={() => {
                setActiveIdx(idx);
                setConsoleTab("testcase");
              }}
              className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                active
                  ? "border-[#14b8a6]/65 bg-[#14b8a6]/15 text-[var(--text-primary)]"
                  : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  solved
                    ? "bg-[var(--accept)]"
                    : tried
                    ? "bg-[var(--hard)]"
                    : "bg-[var(--text-muted)]/40"
                }`}
              />
              <span>Q{idx + 1}</span>
              <span
                className={`font-mono text-[10px] ${
                  it.track === "dsa" ? "text-[#ffa116]" : "text-[#38bdf8]"
                }`}
              >
                {it.track.toUpperCase()}
              </span>
            </button>
          );
        })}
      </div>

      {/* Mobile Tabs (replaces split panes on <768px) */}
      {isMobile && (
        <div
          className="grid shrink-0 grid-cols-3 border-b border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-1.5"
          role="tablist"
          aria-label="Mock workspace tabs"
        >
          {(
            [
              { id: "question", label: "Question" },
              { id: "editor", label: isDsa ? "Code" : "Query" },
              { id: "results", label: "Results" },
            ] as const
          ).map((t) => {
            const active = mobileTab === t.id;
            const hasDot = t.id === "results" && activeResult !== null && !executing;
            const passed =
              activeResult &&
              activeResult.kind !== "error" &&
              activeResult.data.status === "Accepted";
            return (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setMobileTab(t.id)}
                className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-semibold transition-colors ${
                  active
                    ? "bg-[#14b8a6]/15 text-[#14b8a6]"
                    : "text-[var(--text-secondary)]"
                }`}
              >
                <span>{t.label}</span>
                {t.id === "results" && executing && (
                  <Loader2 className="h-3 w-3 animate-spin text-[#14b8a6]" />
                )}
                {hasDot && (
                  <span
                    className={`h-2 w-2 rounded-full ${
                      passed ? "bg-[var(--accept)]" : "bg-[var(--hard)]"
                    }`}
                  />
                )}
              </button>
            );
          })}
        </div>
      )}

      {/* Main Content */}
      <div className="min-h-0 flex-1 p-1.5 sm:p-2">
        {isMobile ? (
          <div className="h-full">
            {mobileTab === "question"
              ? questionPanel
              : mobileTab === "editor"
              ? editorPanel
              : resultsPanel}
          </div>
        ) : (
          <PanelGroup direction="horizontal" autoSaveId="4son-mock-workspace-h">
            <Panel defaultSize={45} minSize={26}>
              {questionPanel}
            </Panel>
            <PanelResizeHandle className="resize-handle-h" />
            <Panel defaultSize={55} minSize={32}>
              <PanelGroup direction="vertical" autoSaveId="4son-mock-workspace-v">
                <Panel defaultSize={60} minSize={26}>
                  {editorPanel}
                </Panel>
                <PanelResizeHandle className="resize-handle-v" />
                <Panel defaultSize={40} minSize={18}>
                  {resultsPanel}
                </Panel>
              </PanelGroup>
            </Panel>
          </PanelGroup>
        )}
      </div>
    </div>
  );
}

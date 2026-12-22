import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Editor, { type OnMount } from "@monaco-editor/react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import {
  ArrowLeft,
  Bookmark,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock,
  CloudUpload,
  Code,
  Copy,
  Database,
  Eraser,
  FileCode2,
  FileText,
  History,
  KeyRound,
  Lightbulb,
  Loader2,
  Maximize2,
  Minimize2,
  Minus,
  NotebookPen,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Tag,
  Timer,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { initOfflineMonaco } from "../lib/monaco";
import type { SqlCaseResult, SqlProblemDetail, SqlSubmission } from "../types/api";
import { DifficultyBadge, SourceBadge, VerdictText } from "../components/Badges";
import {
  SqlConsolePanel,
  type EditableSqlCase,
  type SqlConsoleResult,
} from "../components/SqlConsolePanel";
import { useToast } from "../components/Toast";

initOfflineMonaco();

const FONT_SIZES = [12, 13, 14, 15, 16, 18];

function formatDuration(sec: number): string {
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function getDefaultSqlComment(problem: SqlProblemDetail): string {
  const raw = problem.starter_sql ?? "";
  const lines = raw
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length > 0 && lines.every((l) => l.startsWith("--"))) {
    return raw.endsWith("\n") ? raw : `${raw}\n`;
  }
  return "-- Write your SQLite query below.\n";
}

export function SqlWorkspacePage() {
  const { slug } = useParams<{ slug: string }>();
  const navigate = useNavigate();
  const { activeProfile, theme, sqliteEngine, refreshProfiles } = useApp();
  const { notify } = useToast();

  const [problem, setProblem] = useState<SqlProblemDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [leftTab, setLeftTab] = useState<"description" | "submissions" | "notes">(
    "description"
  );
  const [openHints, setOpenHints] = useState<Record<number, boolean>>({});
  const [showTopics, setShowTopics] = useState(true);
  const [showDdl, setShowDdl] = useState(false);
  const [editorExpanded, setEditorExpanded] = useState(false);

  const [querySql, setQuerySql] = useState("");
  const [fontSizeIdx, setFontSizeIdx] = useState(2);
  const [draftState, setDraftState] = useState<"saved" | "saving" | "dirty">("saved");

  const [timerSec, setTimerSec] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);

  const [consoleTab, setConsoleTab] = useState<"testcase" | "result">("testcase");
  const [cases, setCases] = useState<EditableSqlCase[]>([]);
  const [consoleResult, setConsoleResult] = useState<SqlConsoleResult>(null);
  const [executing, setExecuting] = useState<"run" | "submit" | null>(null);

  const [submissions, setSubmissions] = useState<SqlSubmission[]>([]);
  const [selectedSub, setSelectedSub] = useState<SqlSubmission | null>(null);
  const [notesMd, setNotesMd] = useState("");
  const [notesPreview, setNotesPreview] = useState(false);
  const [notesState, setNotesState] = useState<"saved" | "saving" | "dirty">("saved");
  const [isBookmarked, setIsBookmarked] = useState(false);

  const draftTimerRef = useRef<number | null>(null);
  const notesTimerRef = useRef<number | null>(null);
  const runActionRef = useRef<() => void>(() => {});
  const submitActionRef = useRef<() => void>(() => {});

  useEffect(() => {
    if (!timerRunning) return;
    const id = window.setInterval(() => setTimerSec((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [timerRunning]);

  useEffect(() => {
    if (!slug || !activeProfile) return;
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    setConsoleResult(null);
    setConsoleTab("testcase");
    setOpenHints({});
    setShowDdl(false);
    setTimerSec(0);
    setTimerRunning(false);

    (async () => {
      try {
        const detail = await api.getSqlProblemDetail(slug, activeProfile.id);
        if (cancelled) return;
        setProblem(detail);

        setQuerySql(
          detail.draft_sql !== null ? detail.draft_sql : getDefaultSqlComment(detail)
        );
        setDraftState("saved");
        setNotesMd(detail.notes_md);
        setNotesState("saved");
        setIsBookmarked(detail.is_bookmarked);

        setCases(
          detail.sample_cases.map((sc, i) => ({
            id: `sql-sample-${sc.id}`,
            case_name: sc.case_name || `Case ${i + 1}`,
            seed_sql: sc.seed_sql,
            input_tables: sc.input_tables,
            expected_columns: sc.expected_columns,
            expected_rows: sc.expected_rows,
            isCustom: false,
          }))
        );

        if (detail.next_slug) api.prefetchSqlProblemDetail(detail.next_slug, activeProfile.id);
        if (detail.prev_slug) api.prefetchSqlProblemDetail(detail.prev_slug, activeProfile.id);

        const subs = await api.getSqlSubmissions({
          profile_id: activeProfile.id,
          problem_id: detail.id,
          limit: 50,
        });
        if (!cancelled) setSubmissions(subs);
      } catch (err) {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Failed to load SQL problem.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
      if (draftTimerRef.current) window.clearTimeout(draftTimerRef.current);
      if (notesTimerRef.current) window.clearTimeout(notesTimerRef.current);
    };
  }, [slug, activeProfile?.id]);

  const scheduleDraftSave = useCallback(
    (sql: string) => {
      if (!activeProfile || !problem) return;
      setDraftState("dirty");
      if (draftTimerRef.current) window.clearTimeout(draftTimerRef.current);
      draftTimerRef.current = window.setTimeout(async () => {
        setDraftState("saving");
        try {
          await api.saveSqlDraft({
            profile_id: activeProfile.id,
            problem_id: problem.id,
            query_sql: sql,
          });
          setDraftState("saved");
        } catch {
          setDraftState("dirty");
        }
      }, 1500);
    },
    [activeProfile, problem]
  );

  const handleCodeChange = (val: string | undefined) => {
    const next = val ?? "";
    setQuerySql(next);
    scheduleDraftSave(next);
  };

  const handleClearEditor = () => {
    if (!problem) return;
    const clean = getDefaultSqlComment(problem);
    setQuerySql(clean);
    scheduleDraftSave(clean);
    notify("SQL editor cleared", "info");
  };

  const handleNotesChange = (nextVal: string) => {
    setNotesMd(nextVal);
    if (!activeProfile || !problem) return;
    setNotesState("dirty");
    if (notesTimerRef.current) window.clearTimeout(notesTimerRef.current);
    notesTimerRef.current = window.setTimeout(async () => {
      setNotesState("saving");
      try {
        await api.saveSqlNotes({
          profile_id: activeProfile.id,
          problem_id: problem.id,
          notes_md: nextVal,
        });
        setNotesState("saved");
      } catch {
        setNotesState("dirty");
      }
    }, 900);
  };

  const handleToggleBookmark = async () => {
    if (!activeProfile || !problem) return;
    const next = !isBookmarked;
    setIsBookmarked(next);
    try {
      await api.saveSqlNotes({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        is_bookmarked: next,
      });
      notify(next ? "SQL problem bookmarked" : "Bookmark removed", "info");
    } catch {
      setIsBookmarked(!next);
    }
  };

  const handleRun = useCallback(async () => {
    if (!activeProfile || !problem || executing) return;
    setExecuting("run");
    setConsoleTab("result");
    try {
      const res = await api.runSqlQuery({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        query_sql: querySql,
        custom_cases: cases.map((c) => ({
          case_name: c.case_name,
          seed_sql: c.seed_sql,
          expected_columns: c.expected_columns,
          expected_rows: c.expected_rows,
        })),
      });
      setConsoleResult({ kind: "run", data: res });
    } catch (err) {
      setConsoleResult({
        kind: "error",
        message: err instanceof Error ? err.message : "SQL execution failed.",
      });
    } finally {
      setExecuting(null);
    }
  }, [activeProfile, problem, executing, querySql, cases]);

  const handleSubmit = useCallback(async () => {
    if (!activeProfile || !problem || executing) return;
    setExecuting("submit");
    setConsoleTab("result");
    try {
      const res = await api.submitSqlQuery({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        query_sql: querySql,
      });
      setConsoleResult({ kind: "submit", data: res });

      if (res.status === "Accepted") {
        setTimerRunning(false);
        notify(`SQL Accepted in ${res.runtime_ms}ms! Streak: ${res.current_streak}d`, "success");
      } else {
        notify(`${res.status} (${res.passed_cases}/${res.total_cases} cases passed)`, "error");
      }

      const [subs, refreshed] = await Promise.all([
        api.getSqlSubmissions({
          profile_id: activeProfile.id,
          problem_id: problem.id,
          limit: 50,
        }),
        api.getSqlProblemDetail(problem.slug, activeProfile.id, true),
      ]);
      setSubmissions(subs);
      setProblem((prev) => (prev ? { ...prev, status: refreshed.status } : refreshed));
      if (res.status === "Accepted") void refreshProfiles();
    } catch (err) {
      setConsoleResult({
        kind: "error",
        message: err instanceof Error ? err.message : "SQL submission failed.",
      });
    } finally {
      setExecuting(null);
    }
  }, [activeProfile, problem, executing, querySql, refreshProfiles, notify]);

  useEffect(() => {
    runActionRef.current = () => void handleRun();
    submitActionRef.current = () => void handleSubmit();
  }, [handleRun, handleSubmit]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "'") {
        e.preventDefault();
        runActionRef.current();
      } else if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        submitActionRef.current();
      }
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, []);

  const handleEditorMount: OnMount = (editor, monacoInstance) => {
    editor.addCommand(
      monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.Quote,
      () => runActionRef.current()
    );
    editor.addCommand(
      monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.Enter,
      () => submitActionRef.current()
    );
  };

  const handleAddFailedCase = useCallback(
    (fc: SqlCaseResult) => {
      setCases((prev) => [
        ...prev,
        {
          id: `failed-sql-${Date.now()}`,
          case_name: fc.case_name || `Failed #${fc.case_index + 1}`,
          seed_sql: fc.seed_sql,
          input_tables: fc.input_tables,
          expected_columns: fc.expected_columns,
          expected_rows: fc.expected_rows,
          isCustom: true,
        },
      ]);
      setConsoleTab("testcase");
      notify("Added failing case to testcases", "info");
    },
    [notify]
  );

  if (loading) {
    return (
      <div className="flex h-[calc(100vh-48px)] items-center justify-center gap-2 text-xs text-[var(--text-muted)]">
        <Loader2 className="h-4 w-4 animate-spin text-[#38bdf8]" />
        <span>Loading SQL workspace...</span>
      </div>
    );
  }

  if (loadError || !problem) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <p className="mb-4 text-sm text-[var(--hard)]">
          {loadError ?? "SQL problem not found."}
        </p>
        <Link
          to="/sql"
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#38bdf8] px-4 py-2 text-xs font-semibold text-[#0b1924]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to SQL Problems
        </Link>
      </div>
    );
  }

  const editorPanel = (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
      {/* SQL Editor Toolbar */}
      <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-md border border-[#38bdf8]/35 bg-[#38bdf8]/12 px-2.5 py-1 text-xs font-semibold text-[#38bdf8]">
            <Database className="h-3.5 w-3.5" />
            SQL (SQLite)
          </span>
          <span className="hidden font-mono text-[11px] text-[var(--text-muted)] sm:inline">
            {sqliteEngine?.version ?? "query.sql"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span className="flex items-center gap-1 text-[11px] text-[var(--text-muted)]">
            {draftState === "saving" ? (
              <>
                <Loader2 className="h-3 w-3 animate-spin" />
                <span>Saving...</span>
              </>
            ) : draftState === "dirty" ? (
              <span>Unsaved</span>
            ) : (
              <>
                <Check className="h-3 w-3 text-[var(--accept)]" />
                <span className="hidden sm:inline">Auto-saved</span>
              </>
            )}
          </span>

          <div className="h-4 w-px bg-[var(--border-default)]" />

          <div className="flex items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)]">
            <button
              type="button"
              onClick={() => setFontSizeIdx((i) => Math.max(0, i - 1))}
              disabled={fontSizeIdx === 0}
              aria-label="Decrease editor font size"
              className="cursor-pointer px-1.5 py-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)] disabled:opacity-35"
            >
              <Minus className="h-3 w-3" />
            </button>
            <span className="px-1 font-mono text-[11px] text-[var(--text-secondary)]">
              {FONT_SIZES[fontSizeIdx]}px
            </span>
            <button
              type="button"
              onClick={() =>
                setFontSizeIdx((i) => Math.min(FONT_SIZES.length - 1, i + 1))
              }
              disabled={fontSizeIdx === FONT_SIZES.length - 1}
              aria-label="Increase editor font size"
              className="cursor-pointer px-1.5 py-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)] disabled:opacity-35"
            >
              <Plus className="h-3 w-3" />
            </button>
          </div>

          <button
            type="button"
            onClick={handleClearEditor}
            title="Clear SQL editor back to default note"
            aria-label="Clear SQL editor"
            className="flex cursor-pointer items-center gap-1 rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-1 text-xs text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <Eraser className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Clear</span>
          </button>

          <button
            type="button"
            onClick={() => setEditorExpanded((v) => !v)}
            title={editorExpanded ? "Exit focus mode" : "Expand editor"}
            aria-label={editorExpanded ? "Exit focus mode" : "Expand editor"}
            className="flex cursor-pointer items-center justify-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] p-1 text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            {editorExpanded ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
        </div>
      </div>

      <div className="min-h-0 flex-1">
        <Editor
          height="100%"
          language="sql"
          theme={theme === "oled" ? "4son-oled" : theme === "dark" ? "4son-dark" : "4son-light"}
          value={querySql}
          onChange={handleCodeChange}
          onMount={handleEditorMount}
          options={{
            fontSize: FONT_SIZES[fontSizeIdx],
            fontFamily:
              '"JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 2,
            insertSpaces: true,
            wordWrap: "on",
            padding: { top: 12, bottom: 12 },
            renderLineHighlight: "line",
            smoothScrolling: true,
            cursorBlinking: "smooth",
          }}
        />
      </div>
    </div>
  );

  return (
    <div className="flex h-[calc(100vh-48px)] flex-col overflow-hidden bg-[var(--bg-canvas)]">
      {/* Sticky Workspace Header */}
      <div className="flex h-11 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex min-w-0 items-center gap-1.5">
          <Link
            to="/sql"
            className="flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">SQL Bank</span>
          </Link>

          <div className="mx-1 h-4 w-px bg-[var(--border-default)]" />

          <button
            type="button"
            disabled={!problem.prev_slug}
            onClick={() => problem.prev_slug && navigate(`/sql/${problem.prev_slug}`)}
            aria-label="Previous SQL problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:opacity-35"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            disabled={!problem.next_slug}
            onClick={() => problem.next_slug && navigate(`/sql/${problem.next_slug}`)}
            aria-label="Next SQL problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:opacity-35"
          >
            <ChevronRight className="h-4 w-4" />
          </button>

          <span className="hidden truncate pl-1 text-xs font-medium text-[var(--text-secondary)] md:inline">
            <span className="font-mono text-[var(--text-muted)]">SQL #{problem.number}.</span>{" "}
            {problem.title}
          </span>
        </div>

        {/* Sticky Run & Submit */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={executing !== null}
            title="Run SQL query on sample/custom cases (Ctrl+')"
            className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-surface-hover)] disabled:opacity-50"
          >
            {executing === "run" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#38bdf8]" />
            ) : (
              <Play className="h-3.5 w-3.5 fill-current text-[var(--text-secondary)]" />
            )}
            <span>Run</span>
            <kbd className="hidden rounded bg-[var(--bg-subtle)] px-1 py-0.5 font-mono text-[10px] font-normal text-[var(--text-muted)] sm:inline">
              Ctrl+&apos;
            </kbd>
          </button>

          <button
            type="button"
            onClick={() => void handleSubmit()}
            disabled={executing !== null}
            title="Submit SQL query against all test cases (Ctrl+Enter)"
            className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#2cbb5d] px-3.5 py-1.5 text-xs font-semibold text-[#0d1f13] transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {executing === "submit" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <CloudUpload className="h-3.5 w-3.5" />
            )}
            <span>Submit</span>
            <kbd className="hidden rounded bg-black/15 px-1 py-0.5 font-mono text-[10px] font-medium sm:inline">
              Ctrl+↵
            </kbd>
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <div className="hidden items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] sm:flex">
            <button
              type="button"
              onClick={() => setTimerRunning((r) => !r)}
              aria-label={timerRunning ? "Pause timer" : "Start timer"}
              className={`flex cursor-pointer items-center gap-1.5 px-2 py-1 font-mono text-[11px] ${
                timerRunning
                  ? "text-[#38bdf8]"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {timerRunning ? <Pause className="h-3 w-3" /> : <Timer className="h-3 w-3" />}
              <span>{formatDuration(timerSec)}</span>
            </button>
            {timerSec > 0 && (
              <button
                type="button"
                onClick={() => {
                  setTimerRunning(false);
                  setTimerSec(0);
                }}
                aria-label="Reset timer"
                className="cursor-pointer border-l border-[var(--border-default)] px-1.5 py-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                <RotateCcw className="h-3 w-3" />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={handleToggleBookmark}
            aria-label={isBookmarked ? "Remove bookmark" : "Bookmark SQL problem"}
            className={`flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition-colors ${
              isBookmarked
                ? "bg-[#ffa116]/15 text-[#ffa116]"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Bookmark className={`h-3.5 w-3.5 ${isBookmarked ? "fill-current" : ""}`} />
            <span className="hidden lg:inline">{isBookmarked ? "Saved" : "Bookmark"}</span>
          </button>
        </div>
      </div>

      {/* Main Split-Pane Layout */}
      <div className="min-h-0 flex-1 p-2">
        {editorExpanded ? (
          <PanelGroup direction="vertical" autoSaveId="4son-sql-focus-v">
            <Panel defaultSize={65} minSize={30}>
              {editorPanel}
            </Panel>
            <PanelResizeHandle className="resize-handle-v" />
            <Panel defaultSize={35} minSize={18}>
              <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
                <SqlConsolePanel
                  activeTab={consoleTab}
                  onTabChange={setConsoleTab}
                  cases={cases}
                  onCasesChange={setCases}
                  result={consoleResult}
                  executing={executing}
                  orderSensitive={problem.order_sensitive}
                  onAddFailedCaseToCustom={handleAddFailedCase}
                />
              </div>
            </Panel>
          </PanelGroup>
        ) : (
          <PanelGroup direction="horizontal" autoSaveId="4son-sql-workspace-h">
            {/* LEFT PANEL */}
            <Panel defaultSize={46} minSize={26}>
              <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
                <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2">
                  <div className="flex items-center gap-1" role="tablist">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "description"}
                      onClick={() => setLeftTab("description")}
                      className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                        leftTab === "description"
                          ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      <FileText className="h-3.5 w-3.5 text-[#38bdf8]" />
                      Description
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "submissions"}
                      onClick={() => setLeftTab("submissions")}
                      className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                        leftTab === "submissions"
                          ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      <History className="h-3.5 w-3.5 text-[#ffa116]" />
                      Submissions
                      {submissions.length > 0 && (
                        <span className="rounded-full bg-[var(--bg-surface-elevated)] px-1.5 font-mono text-[10px]">
                          {submissions.length}
                        </span>
                      )}
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "notes"}
                      onClick={() => setLeftTab("notes")}
                      className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                        leftTab === "notes"
                          ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      <NotebookPen className="h-3.5 w-3.5 text-[var(--easy)]" />
                      Notes
                    </button>
                  </div>

                  {problem.status === "Solved" && (
                    <span className="flex items-center gap-1 pr-2 text-xs font-medium text-[var(--accept)]">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Solved
                    </span>
                  )}
                </div>

                <div className="flex-1 overflow-y-auto p-5">
                  {leftTab === "description" && (
                    <div className="space-y-5">
                      <div>
                        <h1 className="text-xl font-bold tracking-tight text-[var(--text-primary)]">
                          <span className="mr-2 font-mono text-base text-[var(--text-muted)]">
                            {problem.number}.
                          </span>
                          {problem.title}
                        </h1>

                        <div className="mt-3 flex flex-wrap items-center gap-2">
                          <DifficultyBadge difficulty={problem.difficulty} />
                          <SourceBadge source={problem.source} />
                          <span className="rounded border border-[#38bdf8]/30 bg-[#38bdf8]/10 px-2 py-0.5 font-mono text-[11px] text-[#38bdf8]">
                            {problem.order_sensitive ? "Order Sensitive" : "Any Order"}
                          </span>
                          <span className="font-mono text-[11px] text-[var(--text-muted)]">
                            {problem.total_test_cases} test cases · {problem.time_limit_ms}ms
                          </span>
                        </div>

                        {problem.topics.length > 0 && (
                          <div className="mt-3">
                            <button
                              type="button"
                              onClick={() => setShowTopics((v) => !v)}
                              className="flex cursor-pointer items-center gap-1 text-[11px] font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                            >
                              <Tag className="h-3 w-3" />
                              <span>SQL Topics ({problem.topics.length})</span>
                              <ChevronDown
                                className={`h-3 w-3 transition-transform ${
                                  showTopics ? "rotate-180" : ""
                                }`}
                              />
                            </button>
                            {showTopics && (
                              <div className="mt-2 flex flex-wrap gap-1.5">
                                {problem.topics.map((t) => (
                                  <span
                                    key={t}
                                    className="rounded-full border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[11px] text-[var(--text-secondary)]"
                                  >
                                    {t}
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                        )}
                      </div>

                      {/* Visual Table Schema Cards */}
                      <div className="space-y-2.5 border-t border-[var(--border-default)] pt-4">
                        <div className="flex items-center justify-between">
                          <span className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                            <Database className="h-3.5 w-3.5 text-[#38bdf8]" />
                            Table Schema
                          </span>
                          <button
                            type="button"
                            onClick={() => setShowDdl((v) => !v)}
                            className="flex cursor-pointer items-center gap-1 rounded px-2 py-0.5 text-[11px] text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                          >
                            <Code className="h-3 w-3" />
                            <span>{showDdl ? "Visual Cards" : "Raw DDL"}</span>
                          </button>
                        </div>

                        {showDdl ? (
                          <pre className="overflow-x-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-3 font-mono text-xs text-[var(--text-primary)]">
                            {problem.schema_sql}
                          </pre>
                        ) : (
                          <div className="grid gap-2.5 sm:grid-cols-2">
                            {problem.schema_meta.map((tbl) => (
                              <div
                                key={tbl.table}
                                className="overflow-hidden rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)]"
                              >
                                <div className="border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-3 py-1.5 font-mono text-xs font-bold text-[#38bdf8]">
                                  {tbl.table}
                                </div>
                                <table className="w-full border-collapse font-mono text-[11px]">
                                  <tbody className="divide-y divide-[var(--border-default)]/60">
                                    {tbl.columns.map((col) => (
                                      <tr key={col.name}>
                                        <td className="px-3 py-1.5 text-[var(--text-primary)]">
                                          <span className="inline-flex items-center gap-1">
                                            {col.pk && (
                                              <KeyRound
                                                className="h-3 w-3 text-[#ffc01e]"
                                                aria-label="Primary key"
                                              />
                                            )}
                                            {col.name}
                                          </span>
                                        </td>
                                        <td className="px-3 py-1.5 text-right text-[var(--text-muted)]">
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

                      {/* Statement Markdown */}
                      <div className="problem-prose border-t border-[var(--border-default)] pt-4">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {problem.description_md}
                        </ReactMarkdown>
                      </div>

                      {/* Examples */}
                      {problem.examples.length > 0 && (
                        <div className="space-y-3">
                          {problem.examples.map((ex, i) => (
                            <div
                              key={i}
                              className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5"
                            >
                              <div className="mb-2 text-xs font-semibold text-[var(--text-primary)]">
                                Example {i + 1}
                              </div>
                              <div className="space-y-2 border-l-2 border-[var(--border-strong)] pl-3 font-mono text-xs">
                                <div>
                                  <span className="font-sans text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                                    Input:
                                  </span>
                                  <pre className="mt-0.5 whitespace-pre-wrap text-[var(--text-primary)]">
                                    {ex.input}
                                  </pre>
                                </div>
                                <div>
                                  <span className="font-sans text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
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

                      {/* Collapsible Hints */}
                      {problem.hints.length > 0 && (
                        <div className="space-y-2 pt-1">
                          {problem.hints.map((hint, idx) => {
                            const open = Boolean(openHints[idx]);
                            return (
                              <div
                                key={idx}
                                className="overflow-hidden rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)]"
                              >
                                <button
                                  type="button"
                                  onClick={() =>
                                    setOpenHints((prev) => ({ ...prev, [idx]: !prev[idx] }))
                                  }
                                  className="flex w-full cursor-pointer items-center justify-between px-3.5 py-2.5 text-left text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)]"
                                >
                                  <span className="flex items-center gap-2">
                                    <Lightbulb className="h-3.5 w-3.5 text-[#ffc01e]" />
                                    Hint {idx + 1}
                                  </span>
                                  <ChevronDown
                                    className={`h-3.5 w-3.5 text-[var(--text-muted)] transition-transform ${
                                      open ? "rotate-180" : ""
                                    }`}
                                  />
                                </button>
                                {open && (
                                  <div className="border-t border-[var(--border-default)] px-3.5 py-2.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                                    {hint}
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}

                  {leftTab === "submissions" && (
                    <div>
                      {submissions.length === 0 ? (
                        <div className="py-12 text-center text-xs text-[var(--text-muted)]">
                          No SQL submissions yet for this problem. Hit{" "}
                          <span className="font-semibold text-[var(--accept)]">Submit</span> to
                          judge your query!
                        </div>
                      ) : (
                        <div className="overflow-hidden rounded-lg border border-[var(--border-default)]">
                          <table className="w-full border-collapse text-left text-xs">
                            <thead>
                              <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                                <th className="px-3 py-2.5">Status</th>
                                <th className="px-3 py-2.5">Runtime</th>
                                <th className="px-3 py-2.5">Cases</th>
                                <th className="px-3 py-2.5 text-right">Submitted</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-[var(--border-default)]">
                              {submissions.map((sub) => (
                                <tr
                                  key={sub.id}
                                  onClick={() => setSelectedSub(sub)}
                                  className="cursor-pointer transition-colors hover:bg-[var(--bg-surface-hover)]"
                                >
                                  <td className="px-3 py-2.5">
                                    <VerdictText verdict={sub.status} />
                                  </td>
                                  <td className="px-3 py-2.5 font-mono text-[var(--text-secondary)]">
                                    {sub.runtime_ms !== null ? (
                                      <span className="inline-flex items-center gap-1">
                                        <Clock className="h-3 w-3 opacity-60" />
                                        {sub.runtime_ms} ms
                                      </span>
                                    ) : (
                                      "—"
                                    )}
                                  </td>
                                  <td className="px-3 py-2.5 font-mono text-[var(--text-secondary)]">
                                    {sub.passed_cases}/{sub.total_cases}
                                  </td>
                                  <td className="px-3 py-2.5 text-right font-mono text-[11px] text-[var(--text-muted)]">
                                    {sub.submitted_at}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}

                  {leftTab === "notes" && (
                    <div className="flex h-full flex-col gap-3">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setNotesPreview(false)}
                            className={`cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium ${
                              !notesPreview
                                ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                            }`}
                          >
                            Write
                          </button>
                          <button
                            type="button"
                            onClick={() => setNotesPreview(true)}
                            className={`cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium ${
                              notesPreview
                                ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                            }`}
                          >
                            Preview
                          </button>
                        </div>

                        <span className="text-[11px] text-[var(--text-muted)]">
                          {notesState === "saving"
                            ? "Saving..."
                            : notesState === "dirty"
                            ? "Unsaved changes"
                            : "Saved locally"}
                        </span>
                      </div>

                      {notesPreview ? (
                        <div className="problem-prose flex-1 overflow-y-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-4">
                          {notesMd.trim() ? (
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                              {notesMd}
                            </ReactMarkdown>
                          ) : (
                            <p className="text-xs text-[var(--text-muted)]">
                              No notes yet. Jot down join keys, window frames, or edge cases.
                            </p>
                          )}
                        </div>
                      ) : (
                        <textarea
                          value={notesMd}
                          onChange={(e) => handleNotesChange(e.target.value)}
                          placeholder="Write Markdown notes here — join strategy, window partition/order, NULL edge cases..."
                          className="min-h-[320px] flex-1 resize-none rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-3.5 font-mono text-xs leading-relaxed text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[#38bdf8] focus:outline-none"
                        />
                      )}
                    </div>
                  )}
                </div>
              </div>
            </Panel>

            <PanelResizeHandle className="resize-handle-h" />

            {/* RIGHT PANE */}
            <Panel defaultSize={54} minSize={32}>
              <PanelGroup direction="vertical" autoSaveId="4son-sql-workspace-v">
                <Panel defaultSize={56} minSize={26}>
                  {editorPanel}
                </Panel>
                <PanelResizeHandle className="resize-handle-v" />
                <Panel defaultSize={44} minSize={20}>
                  <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
                    <SqlConsolePanel
                      activeTab={consoleTab}
                      onTabChange={setConsoleTab}
                      cases={cases}
                      onCasesChange={setCases}
                      result={consoleResult}
                      executing={executing}
                      orderSensitive={problem.order_sensitive}
                      onAddFailedCaseToCustom={handleAddFailedCase}
                    />
                  </div>
                </Panel>
              </PanelGroup>
            </Panel>
          </PanelGroup>
        )}
      </div>

      {/* SQL Submission Inspect Modal */}
      {selectedSub && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          onClick={() => setSelectedSub(null)}
        >
          <div
            className="flex max-h-[82vh] w-full max-w-2xl flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[var(--border-default)] px-5 py-3.5">
              <div className="flex items-center gap-3 text-xs">
                <VerdictText verdict={selectedSub.status} />
                <span className="font-mono text-[var(--text-secondary)]">
                  {selectedSub.passed_cases}/{selectedSub.total_cases} passed
                </span>
                {selectedSub.runtime_ms !== null && (
                  <span className="font-mono text-[var(--text-muted)]">
                    {selectedSub.runtime_ms} ms
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={() => setSelectedSub(null)}
                aria-label="Close modal"
                className="cursor-pointer rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto p-5">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-[var(--text-muted)]">
                  {selectedSub.submitted_at}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(selectedSub.query_sql);
                      notify("Copied SQL query", "info");
                    }}
                    className="flex cursor-pointer items-center gap-1 rounded border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  >
                    <Copy className="h-3.5 w-3.5" />
                    Copy
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setQuerySql(selectedSub.query_sql);
                      scheduleDraftSave(selectedSub.query_sql);
                      setSelectedSub(null);
                      notify("Loaded SQL query into editor", "info");
                    }}
                    className="flex cursor-pointer items-center gap-1 rounded bg-[#38bdf8] px-2.5 py-1 text-xs font-semibold text-[#0b1924]"
                  >
                    <FileCode2 className="h-3.5 w-3.5" />
                    Load into Editor
                  </button>
                </div>
              </div>

              {selectedSub.error_output && (
                <pre className="rounded-lg border border-[var(--hard)]/35 bg-[var(--hard)]/10 p-3 font-mono text-xs text-[var(--hard)]">
                  {selectedSub.error_output}
                </pre>
              )}

              <pre className="max-h-[45vh] overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-3.5 font-mono text-xs leading-relaxed text-[var(--text-primary)]">
                {selectedSub.query_sql}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

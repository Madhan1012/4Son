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
  Copy,
  Eraser,
  FileText,
  FlaskConical,
  History,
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
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api, LANGUAGE_META } from "../lib/api";
import { getDefaultEditorNote } from "../lib/editorDefaults";
import { initOfflineMonaco } from "../lib/monaco";
import type { Language, ProblemDetail, Submission } from "../types/api";
import {
  DifficultyBadge,
  LangMiniBadge,
  SourceBadge,
  VerdictText,
} from "../components/Badges";
import {
  ConsolePanel,
  type ConsoleResult,
  type EditableCase,
} from "../components/ConsolePanel";
import { SubmissionModal } from "../components/SubmissionModal";
import { useToast } from "../components/Toast";

// Initialize tree-shaken offline Monaco only when this lazy workspace chunk loads
initOfflineMonaco();

const LANGUAGES: Language[] = ["python", "c", "rust", "java"];
const FONT_SIZES = [12, 13, 14, 15, 16, 18];

function formatDuration(sec: number): string {
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function ProblemWorkspacePage() {
  const { slug } = useParams<{ slug: string }>();
  const navigate = useNavigate();
  const { activeProfile, theme, toolchains, refreshProfiles } = useApp();
  const { notify } = useToast();

  const [problem, setProblem] = useState<ProblemDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [leftTab, setLeftTab] = useState<"description" | "submissions" | "notes">(
    "description"
  );
  const [openHints, setOpenHints] = useState<Record<number, boolean>>({});
  const [showTopics, setShowTopics] = useState(true);
  const [editorExpanded, setEditorExpanded] = useState(false);

  const [language, setLanguage] = useState<Language>("python");
  const [codeByLang, setCodeByLang] = useState<Partial<Record<Language, string>>>({});
  const [fontSizeIdx, setFontSizeIdx] = useState(2); // 14px
  const [draftState, setDraftState] = useState<"saved" | "saving" | "dirty">("saved");

  // Practice stopwatch timer
  const [timerSec, setTimerSec] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);

  // Console state
  const [consoleTab, setConsoleTab] = useState<"testcase" | "result">("testcase");
  const [cases, setCases] = useState<EditableCase[]>([]);
  const [consoleResult, setConsoleResult] = useState<ConsoleResult>(null);
  const [executing, setExecuting] = useState<"run" | "submit" | null>(null);

  // Submissions & Notes
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [selectedSub, setSelectedSub] = useState<Submission | null>(null);
  const [notesMd, setNotesMd] = useState("");
  const [notesPreview, setNotesPreview] = useState(false);
  const [notesState, setNotesState] = useState<"saved" | "saving" | "dirty">("saved");
  const [isBookmarked, setIsBookmarked] = useState(false);

  const draftTimerRef = useRef<number | null>(null);
  const notesTimerRef = useRef<number | null>(null);
  const runActionRef = useRef<() => void>(() => {});
  const submitActionRef = useRef<() => void>(() => {});

  const currentCode = codeByLang[language] ?? "";

  // Stopwatch tick
  useEffect(() => {
    if (!timerRunning) return;
    const id = window.setInterval(() => setTimerSec((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [timerRunning]);

  // Load problem detail
  useEffect(() => {
    if (!slug || !activeProfile) return;
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    setConsoleResult(null);
    setConsoleTab("testcase");
    setOpenHints({});
    setTimerSec(0);
    setTimerRunning(false);

    (async () => {
      try {
        const detail = await api.getProblemDetail(slug, activeProfile.id);
        if (cancelled) return;
        setProblem(detail);

        const preferred = activeProfile.preferred_lang;
        const initialLang: Language = detail.templates[preferred] ? preferred : "python";
        setLanguage(initialLang);

        // Clean empty editor with comment-only note by default when no user draft exists
        const initialMap: Partial<Record<Language, string>> = {};
        for (const lang of LANGUAGES) {
          const savedDraft = detail.drafts[lang];
          initialMap[lang] =
            savedDraft !== undefined
              ? savedDraft
              : getDefaultEditorNote(detail, lang);
        }
        setCodeByLang(initialMap);
        setDraftState("saved");

        setNotesMd(detail.notes_md);
        setNotesState("saved");
        setIsBookmarked(detail.is_bookmarked);

        setCases(
          detail.sample_cases.map((sc, i) => ({
            id: `sample-${sc.id}`,
            label: `Case ${i + 1}`,
            input_data: sc.input_data,
            expected_output: sc.expected_output,
            isCustom: false,
          }))
        );

        // Quietly prefetch adjacent problems for instant Prev/Next navigation
        if (detail.next_slug) api.prefetchProblemDetail(detail.next_slug, activeProfile.id);
        if (detail.prev_slug) api.prefetchProblemDetail(detail.prev_slug, activeProfile.id);

        const subs = await api.getSubmissions({
          profile_id: activeProfile.id,
          problem_id: detail.id,
          limit: 50,
        });
        if (!cancelled) setSubmissions(subs);
      } catch (err) {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Failed to load problem.");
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

  // Debounced draft save (1.5s)
  const scheduleDraftSave = useCallback(
    (lang: Language, code: string) => {
      if (!activeProfile || !problem) return;
      setDraftState("dirty");
      if (draftTimerRef.current) window.clearTimeout(draftTimerRef.current);
      draftTimerRef.current = window.setTimeout(async () => {
        setDraftState("saving");
        try {
          await api.saveDraft({
            profile_id: activeProfile.id,
            problem_id: problem.id,
            language: lang,
            code,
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
    const nextCode = val ?? "";
    setCodeByLang((prev) => ({ ...prev, [language]: nextCode }));
    scheduleDraftSave(language, nextCode);
  };

  const handleClearEditor = () => {
    if (!problem) return;
    const cleanNote = getDefaultEditorNote(problem, language);
    setCodeByLang((prev) => ({ ...prev, [language]: cleanNote }));
    scheduleDraftSave(language, cleanNote);
    notify("Editor cleared", "info");
  };

  // Notes auto-save
  const handleNotesChange = (nextVal: string) => {
    setNotesMd(nextVal);
    if (!activeProfile || !problem) return;
    setNotesState("dirty");
    if (notesTimerRef.current) window.clearTimeout(notesTimerRef.current);
    notesTimerRef.current = window.setTimeout(async () => {
      setNotesState("saving");
      try {
        await api.saveNotes({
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
      await api.saveNotes({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        is_bookmarked: next,
      });
      notify(next ? "Problem bookmarked" : "Bookmark removed", "info");
    } catch {
      setIsBookmarked(!next);
    }
  };

  const handleRun = useCallback(async () => {
    if (!activeProfile || !problem || executing) return;
    setExecuting("run");
    setConsoleTab("result");
    try {
      const res = await api.runCode({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        language,
        code: codeByLang[language] ?? "",
        custom_cases: cases.map((c) => ({
          input_data: c.input_data,
          expected_output: c.expected_output,
        })),
      });
      setConsoleResult({ kind: "run", data: res });
    } catch (err) {
      setConsoleResult({
        kind: "error",
        message: err instanceof Error ? err.message : "Execution failed.",
      });
    } finally {
      setExecuting(null);
    }
  }, [activeProfile, problem, executing, language, codeByLang, cases]);

  const handleSubmit = useCallback(async () => {
    if (!activeProfile || !problem || executing) return;
    setExecuting("submit");
    setConsoleTab("result");
    try {
      const res = await api.submitCode({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        language,
        code: codeByLang[language] ?? "",
      });
      setConsoleResult({ kind: "submit", data: res });

      if (res.status === "Accepted") {
        setTimerRunning(false);
        notify(
          `Accepted in ${res.runtime_ms}ms! Streak: ${res.current_streak}d`,
          "success"
        );
      } else {
        notify(`${res.status} (${res.passed_cases}/${res.total_cases} passed)`, "error");
      }

      // Refresh submissions, problem solved badge, and navbar streak
      const [subs, refreshedDetail] = await Promise.all([
        api.getSubmissions({
          profile_id: activeProfile.id,
          problem_id: problem.id,
          limit: 50,
        }),
        api.getProblemDetail(problem.slug, activeProfile.id, true),
      ]);
      setSubmissions(subs);
      setProblem((prev) =>
        prev
          ? {
              ...prev,
              status: refreshedDetail.status,
              solved_languages: refreshedDetail.solved_languages,
            }
          : refreshedDetail
      );
      if (res.status === "Accepted") {
        void refreshProfiles();
      }
    } catch (err) {
      setConsoleResult({
        kind: "error",
        message: err instanceof Error ? err.message : "Submission failed.",
      });
    } finally {
      setExecuting(null);
    }
  }, [activeProfile, problem, executing, language, codeByLang, refreshProfiles, notify]);

  useEffect(() => {
    runActionRef.current = () => void handleRun();
    submitActionRef.current = () => void handleSubmit();
  }, [handleRun, handleSubmit]);

  // Global keyboard shortcuts: Ctrl+' (Run), Ctrl+Enter (Submit)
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

  const handleAddCustomCase = useCallback(
    (input: string, expected: string) => {
      setCases((prev) => [
        ...prev,
        {
          id: `custom-${Date.now()}`,
          label: `Case ${prev.length + 1}`,
          input_data: input,
          expected_output: expected,
          isCustom: true,
        },
      ]);
      setConsoleTab("testcase");
      notify("Added to custom testcases", "info");
    },
    [notify]
  );

  const handleCopyText = async (text: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      notify(`Copied ${label}`, "info");
    } catch {
      // ignore clipboard errors
    }
  };

  const handleLoadSubmission = (sub: Submission) => {
    setLanguage(sub.language);
    setCodeByLang((prev) => ({ ...prev, [sub.language]: sub.code }));
    scheduleDraftSave(sub.language, sub.code);
    notify(`Loaded ${LANGUAGE_META[sub.language].label} submission into editor`, "info");
  };

  if (loading) {
    return (
      <div className="flex h-[calc(100vh-48px)] items-center justify-center gap-2 text-xs text-[var(--text-muted)]">
        <Loader2 className="h-4 w-4 animate-spin text-[#ffa116]" />
        <span>Loading workspace...</span>
      </div>
    );
  }

  if (loadError || !problem) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <p className="mb-4 text-sm text-[var(--hard)]">
          {loadError ?? "Problem not found."}
        </p>
        <Link
          to="/problems"
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#ffa116] px-4 py-2 text-xs font-semibold text-[#1a1a1a]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Problems
        </Link>
      </div>
    );
  }

  const activeToolchainReady = toolchains ? toolchains[language]?.available : true;

  const editorPanel = (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
      {/* Editor Toolbar */}
      <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex items-center gap-2">
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value as Language)}
            aria-label="Programming language"
            className="cursor-pointer rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-semibold text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
          >
            {LANGUAGES.map((lang) => (
              <option key={lang} value={lang}>
                {LANGUAGE_META[lang].label}
                {toolchains && !toolchains[lang]?.available ? " (Missing)" : ""}
              </option>
            ))}
          </select>

          <span className="hidden font-mono text-[11px] text-[var(--text-muted)] sm:inline">
            {LANGUAGE_META[language].fileExt}
          </span>

          {!activeToolchainReady && (
            <span className="rounded bg-[var(--hard)]/15 px-2 py-0.5 text-[11px] font-medium text-[var(--hard)]">
              Toolchain not installed
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {/* Auto-save indicator */}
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

          {/* Font size toggle */}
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

          {/* Clear Editor */}
          <button
            type="button"
            onClick={handleClearEditor}
            title="Clear editor back to default note"
            aria-label="Clear editor"
            className="flex cursor-pointer items-center gap-1 rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-1 text-xs text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <Eraser className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Clear</span>
          </button>

          {/* Maximize / Restore Editor */}
          <button
            type="button"
            onClick={() => setEditorExpanded((v) => !v)}
            title={editorExpanded ? "Exit focus mode" : "Expand editor focus mode"}
            aria-label={editorExpanded ? "Exit editor focus mode" : "Expand editor"}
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

      {/* Monaco Editor Canvas */}
      <div className="min-h-0 flex-1">
        <Editor
          height="100%"
          language={LANGUAGE_META[language].monacoId}
          theme={theme === "oled" ? "4son-oled" : theme === "dark" ? "4son-dark" : "4son-light"}
          value={currentCode}
          onChange={handleCodeChange}
          onMount={handleEditorMount}
          options={{
            fontSize: FONT_SIZES[fontSizeIdx],
            fontFamily:
              '"JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 4,
            insertSpaces: true,
            wordWrap: "off",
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
      {/* Sticky Workspace Action Toolbar */}
      <div className="flex h-11 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex min-w-0 items-center gap-1.5">
          <Link
            to="/problems"
            className="flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Problem List</span>
          </Link>

          <div className="mx-1 h-4 w-px bg-[var(--border-default)]" />

          <button
            type="button"
            disabled={!problem.prev_slug}
            onClick={() => problem.prev_slug && navigate(`/problems/${problem.prev_slug}`)}
            aria-label="Previous problem"
            title="Previous problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-35"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            disabled={!problem.next_slug}
            onClick={() => problem.next_slug && navigate(`/problems/${problem.next_slug}`)}
            aria-label="Next problem"
            title="Next problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-35"
          >
            <ChevronRight className="h-4 w-4" />
          </button>

          <span className="hidden truncate pl-1 text-xs font-medium text-[var(--text-secondary)] md:inline">
            <span className="font-mono text-[var(--text-muted)]">{problem.number}.</span>{" "}
            {problem.title}
          </span>
        </div>

        {/* Sticky Run & Submit Controls */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={executing !== null || !activeToolchainReady}
            title="Run sample / custom test cases (Ctrl+')"
            className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-surface-hover)] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {executing === "run" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#ffa116]" />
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
            disabled={executing !== null || !activeToolchainReady}
            title="Submit against all test cases (Ctrl+Enter)"
            className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#2cbb5d] px-3.5 py-1.5 text-xs font-semibold text-[#0d1f13] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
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

        {/* Practice Timer & Bookmark */}
        <div className="flex items-center gap-1.5">
          <div className="hidden items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] sm:flex">
            <button
              type="button"
              onClick={() => setTimerRunning((r) => !r)}
              aria-label={timerRunning ? "Pause practice timer" : "Start practice timer"}
              title={timerRunning ? "Pause timer" : "Start practice timer"}
              className={`flex cursor-pointer items-center gap-1.5 px-2 py-1 font-mono text-[11px] transition-colors ${
                timerRunning
                  ? "text-[#ffa116]"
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
                title="Reset timer"
                className="cursor-pointer border-l border-[var(--border-default)] px-1.5 py-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                <RotateCcw className="h-3 w-3" />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={handleToggleBookmark}
            aria-label={isBookmarked ? "Remove bookmark" : "Bookmark problem"}
            title={isBookmarked ? "Bookmarked" : "Bookmark problem"}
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

      {/* Main Split-Pane Workspace (or Fullscreen Focus Editor) */}
      <div className="min-h-0 flex-1 p-2">
        {editorExpanded ? (
          <PanelGroup direction="vertical" autoSaveId="4son-workspace-focus-v">
            <Panel defaultSize={72} minSize={35}>
              {editorPanel}
            </Panel>
            <PanelResizeHandle className="resize-handle-v" />
            <Panel defaultSize={28} minSize={15}>
              <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
                <ConsolePanel
                  activeTab={consoleTab}
                  onTabChange={setConsoleTab}
                  cases={cases}
                  onCasesChange={setCases}
                  result={consoleResult}
                  executing={executing}
                  onAddFailedCaseToCustom={handleAddCustomCase}
                />
              </div>
            </Panel>
          </PanelGroup>
        ) : (
          <PanelGroup direction="horizontal" autoSaveId="4son-workspace-h">
            {/* LEFT PANEL: Description / Submissions / Notes */}
            <Panel defaultSize={46} minSize={26}>
              <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
                {/* Left Tabs */}
                <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2">
                  <div className="flex items-center gap-1" role="tablist" aria-label="Problem sections">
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
                      <FileText className="h-3.5 w-3.5 text-[#3b82f6]" />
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

                {/* Left Panel Content */}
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
                          <span className="rounded border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[11px] text-[var(--text-secondary)]">
                            {problem.io_mode === "driver" ? "Driver Mode" : "stdin/stdout"}
                          </span>
                          <span className="font-mono text-[11px] text-[var(--text-muted)]">
                            {problem.time_limit_ms}ms · {problem.memory_limit_mb}MB ·{" "}
                            {problem.total_test_cases} cases
                          </span>
                        </div>

                        {problem.solved_languages.length > 0 && (
                          <div className="mt-2.5 flex items-center gap-1.5">
                            <span className="text-[11px] text-[var(--text-muted)]">
                              Solved in:
                            </span>
                            {problem.solved_languages.map((l) => (
                              <LangMiniBadge key={l} language={l} />
                            ))}
                          </div>
                        )}

                        {problem.topics.length > 0 && (
                          <div className="mt-3">
                            <button
                              type="button"
                              onClick={() => setShowTopics((v) => !v)}
                              className="flex cursor-pointer items-center gap-1 text-[11px] font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                            >
                              <Tag className="h-3 w-3" />
                              <span>Topics ({problem.topics.length})</span>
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

                      {/* Problem Statement Markdown */}
                      <div className="problem-prose border-t border-[var(--border-default)] pt-4">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {problem.description_md}
                        </ReactMarkdown>
                      </div>

                      {/* Formatted Examples with Copy & Try in Testcase */}
                      {problem.examples.length > 0 && (
                        <div className="space-y-3">
                          {problem.examples.map((ex, i) => (
                            <div
                              key={i}
                              className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5"
                            >
                              <div className="mb-2 flex items-center justify-between gap-2">
                                <span className="text-xs font-semibold text-[var(--text-primary)]">
                                  Example {i + 1}
                                </span>
                                <div className="flex items-center gap-1">
                                  <button
                                    type="button"
                                    onClick={() =>
                                      void handleCopyText(ex.input, `Example ${i + 1} input`)
                                    }
                                    className="flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                                  >
                                    <Copy className="h-3 w-3" />
                                    Copy
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleAddCustomCase(ex.input, ex.output)}
                                    className="flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[#ffa116]"
                                  >
                                    <FlaskConical className="h-3 w-3" />
                                    Test
                                  </button>
                                </div>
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

                      {/* Constraints Box */}
                      <div className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5">
                        <div className="mb-2 text-xs font-semibold text-[var(--text-primary)]">
                          Constraints
                        </div>
                        <div className="problem-prose text-xs">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {problem.constraints_md}
                          </ReactMarkdown>
                        </div>
                      </div>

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
                          No submissions yet for this problem. Hit{" "}
                          <span className="font-semibold text-[var(--accept)]">Submit</span> to
                          judge your solution!
                        </div>
                      ) : (
                        <div className="overflow-hidden rounded-lg border border-[var(--border-default)]">
                          <table className="w-full border-collapse text-left text-xs">
                            <thead>
                              <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                                <th className="px-3 py-2.5">Status</th>
                                <th className="px-3 py-2.5">Lang</th>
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
                                  <td className="px-3 py-2.5">
                                    <span className="rounded bg-[var(--bg-surface-elevated)] px-1.5 py-0.5 font-mono text-[11px]">
                                      {LANGUAGE_META[sub.language].label}
                                    </span>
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

                        <div className="flex items-center gap-3">
                          <span className="text-[11px] text-[var(--text-muted)]">
                            {notesState === "saving"
                              ? "Saving..."
                              : notesState === "dirty"
                              ? "Unsaved changes"
                              : "Saved locally"}
                          </span>
                          <button
                            type="button"
                            onClick={handleToggleBookmark}
                            className={`flex cursor-pointer items-center gap-1 rounded-md border px-2 py-1 text-xs font-medium ${
                              isBookmarked
                                ? "border-[#ffa116]/40 bg-[#ffa116]/15 text-[#ffa116]"
                                : "border-[var(--border-default)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
                            }`}
                          >
                            <Bookmark
                              className={`h-3.5 w-3.5 ${isBookmarked ? "fill-current" : ""}`}
                            />
                            {isBookmarked ? "Bookmarked" : "Bookmark"}
                          </button>
                        </div>
                      </div>

                      {notesPreview ? (
                        <div className="problem-prose flex-1 overflow-y-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-4">
                          {notesMd.trim() ? (
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                              {notesMd}
                            </ReactMarkdown>
                          ) : (
                            <p className="text-xs text-[var(--text-muted)]">
                              No notes yet. Switch to Write to jot down complexity notes, edge
                              cases, or intuition.
                            </p>
                          )}
                        </div>
                      ) : (
                        <textarea
                          value={notesMd}
                          onChange={(e) => handleNotesChange(e.target.value)}
                          placeholder="Write Markdown notes here — time/space complexity, key invariants, edge cases..."
                          className="min-h-[320px] flex-1 resize-none rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-3.5 font-mono text-xs leading-relaxed text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
                        />
                      )}
                    </div>
                  )}
                </div>
              </div>
            </Panel>

            <PanelResizeHandle className="resize-handle-h" />

            {/* RIGHT PANE: Vertical Split (Editor + Console) */}
            <Panel defaultSize={54} minSize={32}>
              <PanelGroup direction="vertical" autoSaveId="4son-workspace-v">
                <Panel defaultSize={64} minSize={28}>
                  {editorPanel}
                </Panel>

                <PanelResizeHandle className="resize-handle-v" />

                <Panel defaultSize={36} minSize={18}>
                  <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
                    <ConsolePanel
                      activeTab={consoleTab}
                      onTabChange={setConsoleTab}
                      cases={cases}
                      onCasesChange={setCases}
                      result={consoleResult}
                      executing={executing}
                      onAddFailedCaseToCustom={handleAddCustomCase}
                    />
                  </div>
                </Panel>
              </PanelGroup>
            </Panel>
          </PanelGroup>
        )}
      </div>

      <SubmissionModal
        submission={selectedSub}
        onClose={() => setSelectedSub(null)}
        onLoadIntoEditor={handleLoadSubmission}
      />
    </div>
  );
}

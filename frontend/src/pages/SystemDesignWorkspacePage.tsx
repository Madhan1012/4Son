import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Editor, { type OnMount } from "@monaco-editor/react";
import type { editor as MonacoEditor } from "monaco-editor";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import {
  AlertTriangle,
  ArrowLeft,
  Bookmark,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Clock,
  CloudUpload,
  Code2,
  Eraser,
  Eye,
  EyeOff,
  FileText,
  History,
  Lightbulb,
  Loader2,
  Lock,
  Maximize2,
  Minimize2,
  Minus,
  Network,
  NotebookPen,
  Pause,
  PenTool,
  Play,
  Plus,
  RotateCcw,
  Save,
  Sparkles,
  Tag,
  Timer,
  Unlock,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api, LANGUAGE_META } from "../lib/api";
import { initOfflineMonaco } from "../lib/monaco";
import type {
  Language,
  SdAttempt,
  SdProblemDetail,
  SdReadiness,
  Submission,
} from "../types/api";
import {
  DifficultyBadge,
  LangMiniBadge,
  VerdictText,
} from "../components/Badges";
import {
  ConsolePanel,
  type ConsoleResult,
  type EditableCase,
} from "../components/ConsolePanel";
import {
  FreehandCanvas,
  parseWhiteboardState,
  type WhiteboardState,
} from "../components/FreehandCanvas";
import { MermaidDiagram } from "../components/MermaidDiagram";
import {
  NodeArrowCanvas,
  parseDiagramState,
  type NodeDiagramState,
} from "../components/NodeArrowCanvas";
import { SubmissionModal } from "../components/SubmissionModal";
import { MobileCodeToolbar } from "../components/MobileCodeToolbar";
import { useToast } from "../components/Toast";
import { useIsMobile } from "../lib/useMediaQuery";

initOfflineMonaco();

const LANGUAGES: Language[] = ["python", "c", "rust", "java"];
const FONT_SIZES = [12, 13, 14, 15, 16, 18];

const DOMAIN_BADGE: Record<string, string> = {
  AI: "border-[#a855f7]/35 bg-[#a855f7]/12 text-[#c084fc]",
  Servers: "border-[#38bdf8]/35 bg-[#38bdf8]/12 text-[#38bdf8]",
  Harnesses: "border-[#ffa116]/35 bg-[#ffa116]/12 text-[#ffa116]",
};

function formatDuration(sec: number): string {
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function SystemDesignWorkspacePage() {
  const { slug } = useParams<{ slug: string }>();
  const navigate = useNavigate();
  const { activeProfile, theme, toolchains, refreshProfiles } = useApp();
  const { notify } = useToast();

  const [problem, setProblem] = useState<SdProblemDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Left panel tabs
  const [leftTab, setLeftTab] = useState<
    "overview" | "codelab" | "reference" | "history" | "notes"
  >("overview");
  const [mobileTab, setMobileTab] = useState<"brief" | "canvas" | "studio" | "results">("brief");
  const [mobileCanvasMode, setMobileCanvasMode] = useState<"diagram" | "whiteboard">("diagram");
  const isMobile = useIsMobile();
  const [refUnlocked, setRefUnlocked] = useState(false);
  const [openHints, setOpenHints] = useState<Record<number, boolean>>({});
  const [showTopics, setShowTopics] = useState(true);

  // Togglable visual canvases (independently hideable / showable!)
  const [showNodeArrow, setShowNodeArrow] = useState(true);
  const [showWhiteboard, setShowWhiteboard] = useState(false);
  const [studioTab, setStudioTab] = useState<"code" | "doc" | "rubric">("doc");
  const [docMode, setDocMode] = useState<"edit" | "preview">("edit");
  const [editorExpanded, setEditorExpanded] = useState(false);

  // Design studio state (auto-saved to SQLite)
  const [docMd, setDocMd] = useState("");
  const [diagramState, setDiagramState] = useState<NodeDiagramState>({
    nodes: [],
    edges: [],
  });
  const [whiteboardState, setWhiteboardState] = useState<WhiteboardState>({
    items: [],
  });
  const [rubricChecks, setRubricChecks] = useState<string[]>([]);
  const [readiness, setReadiness] = useState<SdReadiness>("Solid");
  const [designDraftState, setDesignDraftState] = useState<
    "saved" | "saving" | "dirty"
  >("saved");
  const [savingAttempt, setSavingAttempt] = useState(false);

  // 4-Language Code Lab state (Python, C, Rust, Java)
  const [language, setLanguage] = useState<Language>("python");
  const [codeByLang, setCodeByLang] = useState<Partial<Record<Language, string>>>({});
  const [fontSizeIdx, setFontSizeIdx] = useState(2);
  const [codeDraftState, setCodeDraftState] = useState<
    "saved" | "saving" | "dirty"
  >("saved");
  const [consoleTab, setConsoleTab] = useState<"testcase" | "result">("testcase");
  const [cases, setCases] = useState<EditableCase[]>([]);
  const [consoleResult, setConsoleResult] = useState<ConsoleResult>(null);
  const [executing, setExecuting] = useState<"run" | "submit" | null>(null);

  // History & Notes
  const [attempts, setAttempts] = useState<SdAttempt[]>([]);
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [historySubTab, setHistorySubTab] = useState<"snapshots" | "code">(
    "snapshots"
  );
  const [selectedSub, setSelectedSub] = useState<Submission | null>(null);
  const [notesMd, setNotesMd] = useState("");
  const [notesPreview, setNotesPreview] = useState(false);
  const [notesState, setNotesState] = useState<"saved" | "saving" | "dirty">(
    "saved"
  );
  const [isBookmarked, setIsBookmarked] = useState(false);

  // Interview stopwatch timer
  const [timerSec, setTimerSec] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);

  const designTimerRef = useRef<number | null>(null);
  const codeTimerRef = useRef<number | null>(null);
  const notesTimerRef = useRef<number | null>(null);
  const editorRef = useRef<MonacoEditor.IStandaloneCodeEditor | null>(null);
  const runActionRef = useRef<() => void>(() => {});
  const submitActionRef = useRef<() => void>(() => {});

  const currentCode = codeByLang[language] ?? "";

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
    setRefUnlocked(false);
    setTimerSec(0);
    setTimerRunning(false);

    (async () => {
      try {
        const detail = await api.getSdProblemDetail(slug, activeProfile.id);
        if (cancelled) return;
        setProblem(detail);

        setDocMd(
          detail.draft.doc_md !== null && detail.draft.doc_md !== ""
            ? detail.draft.doc_md
            : detail.starter_doc_md
        );
        setDiagramState(
          parseDiagramState(detail.draft.diagram_json, detail.starter_diagram)
        );
        setWhiteboardState(parseWhiteboardState(detail.draft.whiteboard_json));
        setRubricChecks(detail.draft.rubric_checks ?? []);
        setReadiness(detail.latest_readiness ?? "Solid");
        setDesignDraftState("saved");

        const preferred = activeProfile.preferred_lang;
        const initialLang: Language = detail.templates[preferred]
          ? preferred
          : "python";
        setLanguage(initialLang);

        const initialCodeMap: Partial<Record<Language, string>> = {};
        for (const lang of LANGUAGES) {
          const saved = detail.code_drafts[lang];
          initialCodeMap[lang] =
            saved !== undefined
              ? saved
              : detail.templates[lang]?.starter_code ?? "";
        }
        setCodeByLang(initialCodeMap);
        setCodeDraftState("saved");

        setCases(
          detail.sample_cases.map((sc, i) => ({
            id: `sd-sample-${sc.id}`,
            label: sc.case_name || `Case ${i + 1}`,
            input_data: sc.input_data,
            expected_output: sc.expected_output,
            isCustom: false,
          }))
        );

        setNotesMd(detail.notes_md);
        setNotesState("saved");
        setIsBookmarked(detail.is_bookmarked);

        if (detail.next_slug)
          api.prefetchSdProblemDetail(detail.next_slug, activeProfile.id);
        if (detail.prev_slug)
          api.prefetchSdProblemDetail(detail.prev_slug, activeProfile.id);

        const [atts, subs] = await Promise.all([
          api.getSdAttempts({
            profile_id: activeProfile.id,
            problem_id: detail.id,
            limit: 30,
          }),
          api.getSdSubmissions({
            profile_id: activeProfile.id,
            problem_id: detail.id,
            limit: 50,
          }),
        ]);
        if (!cancelled) {
          setAttempts(atts);
          setSubmissions(subs);
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(
            err instanceof Error
              ? err.message
              : "Failed to load System Design problem."
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
      if (designTimerRef.current) window.clearTimeout(designTimerRef.current);
      if (codeTimerRef.current) window.clearTimeout(codeTimerRef.current);
      if (notesTimerRef.current) window.clearTimeout(notesTimerRef.current);
    };
  }, [slug, activeProfile?.id]);

  const scheduleDesignSave = useCallback(
    (patch: {
      doc_md?: string;
      diagram_json?: string;
      whiteboard_json?: string;
      rubric_checks?: string[];
    }) => {
      if (!activeProfile || !problem) return;
      setDesignDraftState("dirty");
      if (designTimerRef.current) window.clearTimeout(designTimerRef.current);
      designTimerRef.current = window.setTimeout(async () => {
        setDesignDraftState("saving");
        try {
          await api.saveSdDraft({
            profile_id: activeProfile.id,
            problem_id: problem.id,
            ...patch,
          });
          setDesignDraftState("saved");
        } catch {
          setDesignDraftState("dirty");
        }
      }, 1100);
    },
    [activeProfile, problem]
  );

  const handleDocChange = (nextDoc: string) => {
    setDocMd(nextDoc);
    scheduleDesignSave({ doc_md: nextDoc });
  };

  const handleDiagramChange = (next: NodeDiagramState) => {
    setDiagramState(next);
    scheduleDesignSave({ diagram_json: JSON.stringify(next) });
  };

  const handleWhiteboardChange = (next: WhiteboardState) => {
    setWhiteboardState(next);
    scheduleDesignSave({ whiteboard_json: JSON.stringify(next) });
  };

  const handleToggleRubric = (id: string) => {
    const next = rubricChecks.includes(id)
      ? rubricChecks.filter((c) => c !== id)
      : [...rubricChecks, id];
    setRubricChecks(next);
    scheduleDesignSave({ rubric_checks: next });
  };

  const scheduleCodeDraftSave = useCallback(
    (lang: Language, code: string) => {
      if (!activeProfile || !problem) return;
      setCodeDraftState("dirty");
      if (codeTimerRef.current) window.clearTimeout(codeTimerRef.current);
      codeTimerRef.current = window.setTimeout(async () => {
        setCodeDraftState("saving");
        try {
          await api.saveSdCodeDraft({
            profile_id: activeProfile.id,
            problem_id: problem.id,
            language: lang,
            code,
          });
          setCodeDraftState("saved");
        } catch {
          setCodeDraftState("dirty");
        }
      }, 1200);
    },
    [activeProfile, problem]
  );

  const handleCodeChange = (val: string | undefined) => {
    const next = val ?? "";
    setCodeByLang((prev) => ({ ...prev, [language]: next }));
    scheduleCodeDraftSave(language, next);
  };

  const handleResetCode = () => {
    if (!problem) return;
    const starter = problem.templates[language]?.starter_code ?? "";
    setCodeByLang((prev) => ({ ...prev, [language]: starter }));
    scheduleCodeDraftSave(language, starter);
    notify(`Reset ${LANGUAGE_META[language].label} starter template`, "info");
  };

  const handleNotesChange = (nextVal: string) => {
    setNotesMd(nextVal);
    if (!activeProfile || !problem) return;
    setNotesState("dirty");
    if (notesTimerRef.current) window.clearTimeout(notesTimerRef.current);
    notesTimerRef.current = window.setTimeout(async () => {
      setNotesState("saving");
      try {
        await api.saveSdNotes({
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
      await api.saveSdNotes({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        is_bookmarked: next,
      });
      notify(next ? "System design prompt bookmarked" : "Bookmark removed", "info");
    } catch {
      setIsBookmarked(!next);
    }
  };

  const handleSaveSnapshot = async (markCompleted: boolean) => {
    if (!activeProfile || !problem || savingAttempt) return;
    setSavingAttempt(true);
    try {
      const res = await api.recordSdAttempt({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        doc_md: docMd,
        diagram_json: JSON.stringify(diagramState),
        whiteboard_json: JSON.stringify(whiteboardState),
        rubric_checks: rubricChecks,
        readiness,
        duration_sec: timerSec,
        completed: markCompleted,
      });
      setDesignDraftState("saved");
      if (markCompleted) {
        setTimerRunning(false);
        notify(
          `Design completed (${res.checked_count}/${res.total_checks} rubric · ${res.readiness})! Streak: ${res.current_streak}d`,
          "success"
        );
      } else {
        notify(
          `Saved snapshot (${res.checked_count}/${res.total_checks} rubric)`,
          "info"
        );
      }

      const [atts, refreshed] = await Promise.all([
        api.getSdAttempts({
          profile_id: activeProfile.id,
          problem_id: problem.id,
          limit: 30,
        }),
        api.getSdProblemDetail(problem.slug, activeProfile.id, true),
      ]);
      setAttempts(atts);
      setProblem((prev) =>
        prev
          ? {
              ...prev,
              status: refreshed.status,
              design_completed: refreshed.design_completed,
              latest_readiness: refreshed.latest_readiness,
            }
          : refreshed
      );
      if (markCompleted) void refreshProfiles();
    } catch (err) {
      notify(
        err instanceof Error ? err.message : "Failed to save snapshot.",
        "error"
      );
    } finally {
      setSavingAttempt(false);
    }
  };

  const handleRestoreSnapshot = (att: SdAttempt) => {
    setDocMd(att.doc_md);
    setDiagramState(parseDiagramState(att.diagram_json, problem?.starter_diagram));
    setWhiteboardState(parseWhiteboardState(att.whiteboard_json));
    setRubricChecks(att.rubric_checks);
    setReadiness(att.readiness);
    scheduleDesignSave({
      doc_md: att.doc_md,
      diagram_json: att.diagram_json,
      whiteboard_json: att.whiteboard_json,
      rubric_checks: att.rubric_checks,
    });
    notify(`Restored snapshot from ${att.submitted_at}`, "info");
  };

  const handleRunCode = useCallback(async () => {
    if (!activeProfile || !problem || executing) return;
    setStudioTab("code");
    setExecuting("run");
    setConsoleTab("result");
    if (isMobile) setMobileTab("results");
    try {
      const res = await api.runSdCode({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        language,
        code: currentCode,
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
  }, [activeProfile, problem, executing, language, currentCode, cases]);

  const handleSubmitCode = useCallback(async () => {
    if (!activeProfile || !problem || executing) return;
    setStudioTab("code");
    setExecuting("submit");
    setConsoleTab("result");
    if (isMobile) setMobileTab("results");
    try {
      const res = await api.submitSdCode({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        language,
        code: currentCode,
      });
      setConsoleResult({ kind: "submit", data: res });

      if (res.status === "Accepted") {
        notify(
          `${LANGUAGE_META[language].label} Lab Accepted in ${res.runtime_ms}ms! Streak: ${res.current_streak}d`,
          "success"
        );
      } else {
        notify(
          `${res.status} (${res.passed_cases}/${res.total_cases} cases passed)`,
          "error"
        );
      }

      const [subs, refreshed] = await Promise.all([
        api.getSdSubmissions({
          profile_id: activeProfile.id,
          problem_id: problem.id,
          limit: 50,
        }),
        api.getSdProblemDetail(problem.slug, activeProfile.id, true),
      ]);
      setSubmissions(subs);
      setProblem((prev) =>
        prev
          ? {
              ...prev,
              status: refreshed.status,
              solved_languages: refreshed.solved_languages,
            }
          : refreshed
      );
      if (res.status === "Accepted") void refreshProfiles();
    } catch (err) {
      setConsoleResult({
        kind: "error",
        message: err instanceof Error ? err.message : "Submission failed.",
      });
    } finally {
      setExecuting(null);
    }
  }, [
    activeProfile,
    problem,
    executing,
    language,
    currentCode,
    refreshProfiles,
    notify,
  ]);

  useEffect(() => {
    runActionRef.current = () => void handleRunCode();
    submitActionRef.current = () => void handleSubmitCode();
  }, [handleRunCode, handleSubmitCode]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "'") {
        e.preventDefault();
        runActionRef.current();
      } else if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && studioTab === "code") {
        e.preventDefault();
        submitActionRef.current();
      }
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, [studioTab]);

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

  const handleAddFailedCase = useCallback(
    (input: string, expected: string) => {
      setCases((prev) => [
        ...prev,
        {
          id: `failed-sd-${Date.now()}`,
          label: `Failed #${prev.length + 1}`,
          input_data: input,
          expected_output: expected,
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
      <div className="flex h-[calc(100dvh-var(--header-h))] items-center justify-center gap-2 text-xs text-[var(--text-muted)]">
        <Loader2 className="h-4 w-4 animate-spin text-[#a855f7]" />
        <span>Loading System Design workspace...</span>
      </div>
    );
  }

  if (loadError || !problem) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <p className="mb-4 text-sm text-[var(--hard)]">
          {loadError ?? "System Design problem not found."}
        </p>
        <Link
          to="/system-design"
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#a855f7] px-4 py-2 text-xs font-semibold text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to System Design Bank
        </Link>
      </div>
    );
  }

  const anyCanvasVisible = showNodeArrow || showWhiteboard;
  const checkedCount = problem.rubric.filter((r) =>
    rubricChecks.includes(r.id)
  ).length;
  const activeToolchain = toolchains?.[language];

  const canvasesSection = anyCanvasVisible && (
    <div className="h-full min-h-0">
      {showNodeArrow && showWhiteboard ? (
        <PanelGroup direction="horizontal" autoSaveId="4son-sd-canvases-h">
          <Panel defaultSize={52} minSize={25}>
            <NodeArrowCanvas
              value={diagramState}
              onChange={handleDiagramChange}
              starterDiagram={problem.starter_diagram}
              theme={theme}
              onHide={() => setShowNodeArrow(false)}
            />
          </Panel>
          <PanelResizeHandle className="resize-handle-h" />
          <Panel defaultSize={48} minSize={25}>
            <FreehandCanvas
              value={whiteboardState}
              onChange={handleWhiteboardChange}
              theme={theme}
              onHide={() => setShowWhiteboard(false)}
            />
          </Panel>
        </PanelGroup>
      ) : showNodeArrow ? (
        <NodeArrowCanvas
          value={diagramState}
          onChange={handleDiagramChange}
          starterDiagram={problem.starter_diagram}
          theme={theme}
          onHide={() => setShowNodeArrow(false)}
        />
      ) : (
        <FreehandCanvas
          value={whiteboardState}
          onChange={handleWhiteboardChange}
          theme={theme}
          onHide={() => setShowWhiteboard(false)}
        />
      )}
    </div>
  );

  const codeEditorOnly = (
    <div className="flex h-full flex-col overflow-hidden bg-[var(--bg-surface)]">
      {/* 4-Language Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1.5">
        <div className="flex flex-wrap items-center gap-1">
          {LANGUAGES.map((lang) => {
            const meta = LANGUAGE_META[lang];
            const active = language === lang;
            const solvedLang = problem.solved_languages.includes(lang);
            const avail = toolchains ? toolchains[lang]?.available : true;
            return (
              <button
                key={lang}
                type="button"
                onClick={() => setLanguage(lang)}
                className={`flex cursor-pointer items-center gap-1.5 rounded-md border px-2 py-1 text-xs font-semibold transition-colors ${
                  active
                    ? "border-[#a855f7]/60 bg-[#a855f7]/15 text-[var(--text-primary)]"
                    : "border-transparent bg-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{
                    backgroundColor: avail ? meta.color : "#ef4444",
                  }}
                />
                <span>{isMobile ? meta.short : meta.label}</span>
                {solvedLang && (
                  <Check className="h-3 w-3 text-[var(--accept)]" />
                )}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-1.5">
          <span className="text-[10px] text-[var(--text-muted)]">
            {codeDraftState === "saving"
              ? "Saving..."
              : codeDraftState === "dirty"
              ? "Unsaved"
              : "Saved"}
          </span>
          {!isMobile && (
            <div className="flex items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)]">
              <button
                type="button"
                onClick={() => setFontSizeIdx((i) => Math.max(0, i - 1))}
                disabled={fontSizeIdx === 0}
                aria-label="Decrease font size"
                className="cursor-pointer px-1 py-0.5 text-[var(--text-secondary)] disabled:opacity-35"
              >
                <Minus className="h-3 w-3" />
              </button>
              <span className="px-1 font-mono text-[10px] text-[var(--text-secondary)]">
                {FONT_SIZES[fontSizeIdx]}
              </span>
              <button
                type="button"
                onClick={() =>
                  setFontSizeIdx((i) => Math.min(FONT_SIZES.length - 1, i + 1))
                }
                disabled={fontSizeIdx === FONT_SIZES.length - 1}
                aria-label="Increase font size"
                className="cursor-pointer px-1 py-0.5 text-[var(--text-secondary)] disabled:opacity-35"
              >
                <Plus className="h-3 w-3" />
              </button>
            </div>
          )}
          <button
            type="button"
            onClick={handleResetCode}
            title="Reset starter template"
            className="flex cursor-pointer items-center gap-1 rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-1.5 py-0.5 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <Eraser className="h-3 w-3" />
            <span className="hidden md:inline">Reset</span>
          </button>
          {!isMobile && (
            <button
              type="button"
              onClick={() => setEditorExpanded((v) => !v)}
              title={editorExpanded ? "Exit focus mode" : "Expand code lab"}
              className="cursor-pointer rounded border border-[var(--border-default)] bg-[var(--bg-surface)] p-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              {editorExpanded ? (
                <Minimize2 className="h-3 w-3" />
              ) : (
                <Maximize2 className="h-3 w-3" />
              )}
            </button>
          )}
        </div>
      </div>

      {activeToolchain && !activeToolchain.available && (
        <div className="border-b border-[var(--hard)]/30 bg-[var(--hard)]/10 px-3 py-1.5 text-[11px] text-[var(--hard)]">
          Local toolchain <code>{activeToolchain.command}</code> is not installed on
          PATH.
        </div>
      )}

      <div className="min-h-0 flex-1">
        <Editor
          height="100%"
          language={LANGUAGE_META[language].monacoId}
          theme={theme === "oled" ? "4son-oled" : theme === "dark" ? "4son-dark" : "4son-light"}
          value={currentCode}
          onChange={handleCodeChange}
          onMount={handleEditorMount}
          options={{
            fontSize: isMobile ? Math.min(FONT_SIZES[fontSizeIdx], 13) : FONT_SIZES[fontSizeIdx],
            fontFamily:
              '"JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: language === "python" ? 4 : 2,
            insertSpaces: true,
            wordWrap: "on",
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
          mode="code"
          tabSize={language === "python" ? 4 : 2}
          onRun={() => void handleRunCode()}
          onSubmit={() => void handleSubmitCode()}
          executing={executing}
          disabled={Boolean(activeToolchain && !activeToolchain.available)}
          accentColor="#38bdf8"
          submitLabel="Submit Code"
        />
      )}
    </div>
  );

  const sdConsoleWrap = (
    <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
      <ConsolePanel
        activeTab={consoleTab}
        onTabChange={setConsoleTab}
        cases={cases}
        onCasesChange={setCases}
        result={consoleResult}
        executing={executing}
        onAddFailedCaseToCustom={handleAddFailedCase}
      />
    </div>
  );

  const codeLabBody = isMobile ? (
    codeEditorOnly
  ) : (
    <PanelGroup direction="vertical" autoSaveId="4son-sd-codelab-v">
      <Panel defaultSize={62} minSize={28}>
        {codeEditorOnly}
      </Panel>
      <PanelResizeHandle className="resize-handle-v" />
      <Panel defaultSize={38} minSize={20}>
        <ConsolePanel
          activeTab={consoleTab}
          onTabChange={setConsoleTab}
          cases={cases}
          onCasesChange={setCases}
          result={consoleResult}
          executing={executing}
          onAddFailedCaseToCustom={handleAddFailedCase}
        />
      </Panel>
    </PanelGroup>
  );

  const studioSection = (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
      {/* Studio Tab Bar */}
      <div className="flex h-10 shrink-0 items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2">
        <div className="no-scrollbar flex min-w-0 items-center gap-1 overflow-x-auto" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={studioTab === "doc"}
            onClick={() => setStudioTab("doc")}
            className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium transition-colors sm:px-2.5 ${
              studioTab === "doc"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <FileText className="h-3.5 w-3.5 text-[#c084fc]" />
            <span>
              <span className="hidden sm:inline">Design </span>Doc
            </span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={studioTab === "code"}
            onClick={() => setStudioTab("code")}
            className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium transition-colors sm:px-2.5 ${
              studioTab === "code"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Code2 className="h-3.5 w-3.5 text-[#38bdf8]" />
            <span>
              Code<span className="hidden sm:inline"> Lab (4 Langs)</span>
            </span>
            {problem.solved_languages.length > 0 && (
              <span className="rounded-full bg-[#2cbb5d]/15 px-1.5 font-mono text-[10px] font-semibold text-[var(--accept)]">
                {problem.solved_languages.length}/4
              </span>
            )}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={studioTab === "rubric"}
            onClick={() => setStudioTab("rubric")}
            className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium transition-colors sm:px-2.5 ${
              studioTab === "rubric"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <ClipboardCheck className="h-3.5 w-3.5 text-[var(--accept)]" />
            <span>Rubric</span>
            <span className="rounded-full bg-[var(--bg-surface-elevated)] px-1.5 font-mono text-[10px]">
              {checkedCount}/{problem.rubric.length}
            </span>
          </button>
        </div>

        <div className="flex shrink-0 items-center gap-1.5 pr-0.5 sm:gap-2 sm:pr-1">
          {studioTab === "doc" && (
            <>
              <button
                type="button"
                onClick={() =>
                  setDocMode((m) => (m === "edit" ? "preview" : "edit"))
                }
                className="flex cursor-pointer items-center gap-1 rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                {docMode === "edit" ? (
                  <>
                    <Eye className="h-3 w-3" />
                    Preview
                  </>
                ) : (
                  <>
                    <NotebookPen className="h-3 w-3" />
                    Edit
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={() => handleDocChange(problem.starter_doc_md)}
                title="Reset doc to structured outline"
                className="cursor-pointer rounded px-1.5 py-0.5 text-[11px] text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
              >
                Outline
              </button>
            </>
          )}
          <span className="hidden items-center gap-1 text-[10px] text-[var(--text-muted)] sm:flex">
            {designDraftState === "saving" ? (
              <>
                <Loader2 className="h-3 w-3 animate-spin" />
                Saving...
              </>
            ) : designDraftState === "dirty" ? (
              "Unsaved"
            ) : (
              <>
                <Check className="h-3 w-3 text-[var(--accept)]" />
                Auto-saved
              </>
            )}
          </span>
        </div>
      </div>

      {/* Studio Content */}
      <div className="min-h-0 flex-1 overflow-hidden">
        {studioTab === "code" ? (
          codeLabBody
        ) : studioTab === "doc" ? (
          docMode === "preview" ? (
            <div className="problem-prose h-full overflow-y-auto p-4">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {docMd || "*Start writing your architecture notes...*"}
              </ReactMarkdown>
            </div>
          ) : (
            <textarea
              value={docMd}
              onChange={(e) => handleDocChange(e.target.value)}
              placeholder="Write requirements, back-of-the-envelope capacity math, APIs, data model, and failure trade-offs in Markdown..."
              className="h-full w-full resize-none bg-[var(--bg-surface)] p-4 font-mono text-xs leading-relaxed text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
            />
          )
        ) : (
          /* Self-Review Rubric Panel */
          <div className="h-full overflow-y-auto p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-xs font-bold text-[var(--text-primary)]">
                  Self-Review Architectural Rubric
                </h3>
                <p className="text-[11px] text-[var(--text-muted)]">
                  Verify each critical design trade-off before unlocking the reference
                  solution.
                </p>
              </div>
              <span className="rounded-full border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1 font-mono text-xs font-semibold text-[var(--accept)]">
                {checkedCount} / {problem.rubric.length} covered
              </span>
            </div>

            <div className="space-y-2">
              {problem.rubric.map((item) => {
                const checked = rubricChecks.includes(item.id);
                return (
                  <label
                    key={item.id}
                    className={`flex cursor-pointer items-start gap-2.5 rounded-lg border p-2.5 transition-colors ${
                      checked
                        ? "border-[var(--accept)]/40 bg-[var(--accept)]/8"
                        : "border-[var(--border-default)] bg-[var(--bg-subtle)] hover:bg-[var(--bg-surface-hover)]"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => handleToggleRubric(item.id)}
                      className="mt-0.5 h-3.5 w-3.5 accent-[#2cbb5d]"
                    />
                    <div className="min-w-0 flex-1 text-xs">
                      <span className="mr-1.5 rounded bg-[var(--bg-surface)] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#c084fc]">
                        {item.category}
                      </span>
                      <span className="text-[var(--text-primary)]">{item.text}</span>
                    </div>
                  </label>
                );
              })}
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3">
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-[var(--text-secondary)]">
                  Confidence:
                </span>
                {(
                  ["Needs Review", "Solid", "Interview Ready"] as SdReadiness[]
                ).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setReadiness(lvl)}
                    className={`cursor-pointer rounded-md border px-2 py-1 text-[11px] font-semibold transition-colors ${
                      readiness === lvl
                        ? "border-[#a855f7] bg-[#a855f7]/20 text-[#c084fc]"
                        : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]"
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={savingAttempt}
                  onClick={() => void handleSaveSnapshot(false)}
                  className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-50"
                >
                  <Save className="h-3.5 w-3.5" />
                  Save Snapshot
                </button>
                <button
                  type="button"
                  disabled={savingAttempt}
                  onClick={() => void handleSaveSnapshot(true)}
                  className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#2cbb5d] px-3.5 py-1.5 text-xs font-semibold text-[#0d1f13] hover:opacity-90 disabled:opacity-50"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Mark Complete
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex h-[calc(100dvh-var(--header-h))] flex-col overflow-hidden bg-[var(--bg-canvas)]">
      {/* Sticky Workspace Header */}
      <div className="flex h-11 shrink-0 items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        {/* Left: Back & Nav */}
        <div className="flex min-w-0 items-center gap-1.5">
          <Link
            to="/system-design"
            className="flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">SD Bank</span>
          </Link>

          <div className="mx-0.5 h-4 w-px bg-[var(--border-default)]" />

          <button
            type="button"
            disabled={!problem.prev_slug}
            onClick={() =>
              problem.prev_slug && navigate(`/system-design/${problem.prev_slug}`)
            }
            aria-label="Previous System Design problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:opacity-35"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            disabled={!problem.next_slug}
            onClick={() =>
              problem.next_slug && navigate(`/system-design/${problem.next_slug}`)
            }
            aria-label="Next System Design problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] disabled:opacity-35"
          >
            <ChevronRight className="h-4 w-4" />
          </button>

          <span className="hidden truncate pl-1 text-xs font-medium text-[var(--text-secondary)] xl:inline">
            <span className="font-mono text-[var(--text-muted)]">
              SD #{problem.number}.
            </span>{" "}
            {problem.title}
          </span>
        </div>

        {/* Center: Togglable Canvas Controls (Desktop) + Run/Submit/Complete */}
        <div className="flex items-center gap-1.5">
          {!isMobile && (
            <>
              {/* Togglable Node-Arrow & Free Whiteboard controls */}
              <button
                type="button"
                onClick={() => setShowNodeArrow((v) => !v)}
                aria-pressed={showNodeArrow}
                title="Show or hide Node-Arrow architecture canvas"
                className={`flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                  showNodeArrow
                    ? "border-[#a855f7]/60 bg-[#a855f7]/16 text-[#c084fc]"
                    : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Network className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Node-Arrow</span>
                {showNodeArrow ? (
                  <Eye className="h-3 w-3 opacity-80" />
                ) : (
                  <EyeOff className="h-3 w-3 opacity-60" />
                )}
              </button>

              <button
                type="button"
                onClick={() => setShowWhiteboard((v) => !v)}
                aria-pressed={showWhiteboard}
                title="Show or hide Freehand Whiteboard"
                className={`flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                  showWhiteboard
                    ? "border-[#ffa116]/60 bg-[#ffa116]/16 text-[#ffa116]"
                    : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                <PenTool className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Whiteboard</span>
                {showWhiteboard ? (
                  <Eye className="h-3 w-3 opacity-80" />
                ) : (
                  <EyeOff className="h-3 w-3 opacity-60" />
                )}
              </button>

              <div className="mx-0.5 h-4 w-px bg-[var(--border-default)]" />
            </>
          )}

          {studioTab === "code" ? (
            <>
              <button
                type="button"
                onClick={() => void handleRunCode()}
                disabled={executing !== null}
                title="Run 4-language lab code on sample cases (Ctrl+')"
                className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-50"
              >
                {executing === "run" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-[#38bdf8]" />
                ) : (
                  <Play className="h-3.5 w-3.5 fill-current text-[var(--text-secondary)]" />
                )}
                <span>Run</span>
              </button>
              <button
                type="button"
                onClick={() => void handleSubmitCode()}
                disabled={executing !== null}
                title="Submit 4-language lab code against all cases (Ctrl+Enter)"
                className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#2cbb5d] px-3 py-1 text-xs font-semibold text-[#0d1f13] hover:opacity-90 disabled:opacity-50"
              >
                {executing === "submit" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <CloudUpload className="h-3.5 w-3.5" />
                )}
                <span>Submit Code</span>
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                disabled={savingAttempt}
                onClick={() => void handleSaveSnapshot(false)}
                className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" />
                <span className="hidden md:inline">Snapshot</span>
              </button>
              <button
                type="button"
                disabled={savingAttempt}
                onClick={() => void handleSaveSnapshot(true)}
                className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#2cbb5d] px-3 py-1 text-xs font-semibold text-[#0d1f13] hover:opacity-90 disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Complete</span>
              </button>
            </>
          )}
        </div>

        {/* Right: Stopwatch + Bookmark */}
        <div className="flex items-center gap-1.5">
          <div className="hidden items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] md:flex">
            <button
              type="button"
              onClick={() => setTimerRunning((r) => !r)}
              aria-label={timerRunning ? "Pause timer" : "Start timer"}
              className={`flex cursor-pointer items-center gap-1.5 px-2 py-1 font-mono text-[11px] ${
                timerRunning
                  ? "text-[#c084fc]"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {timerRunning ? (
                <Pause className="h-3 w-3" />
              ) : (
                <Timer className="h-3 w-3" />
              )}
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
            aria-label={isBookmarked ? "Remove bookmark" : "Bookmark problem"}
            className={`flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition-colors ${
              isBookmarked
                ? "bg-[#ffa116]/15 text-[#ffa116]"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Bookmark
              className={`h-3.5 w-3.5 ${isBookmarked ? "fill-current" : ""}`}
            />
          </button>
        </div>
      </div>

      {/* Mobile Workspace Tabs (replaces nested split panes on <768px) */}
      {isMobile && (
        <div
          className="grid shrink-0 grid-cols-4 border-b border-[var(--border-default)] bg-[var(--bg-surface)] px-1.5 py-1.5"
          role="tablist"
          aria-label="System design workspace tabs"
        >
          {(
            [
              { id: "brief", label: "Brief" },
              { id: "canvas", label: "Canvas" },
              { id: "studio", label: "Studio" },
              { id: "results", label: "Results" },
            ] as const
          ).map((tab) => {
            const active = mobileTab === tab.id;
            const hasResultDot = tab.id === "results" && consoleResult !== null && !executing;
            const passedAll =
              consoleResult &&
              consoleResult.kind !== "error" &&
              consoleResult.data.status === "Accepted";
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setMobileTab(tab.id)}
                className={`flex cursor-pointer items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-semibold transition-colors ${
                  active
                    ? "bg-[#a855f7]/18 text-[#c084fc]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                <span>{tab.label}</span>
                {tab.id === "results" && executing && (
                  <Loader2 className="h-3 w-3 animate-spin text-[#38bdf8]" />
                )}
                {hasResultDot && (
                  <span
                    className={`h-2 w-2 rounded-full ${
                      passedAll ? "bg-[var(--accept)]" : "bg-[var(--hard)]"
                    }`}
                  />
                )}
              </button>
            );
          })}
        </div>
      )}

      {/* Main Split-Pane Workspace (Desktop) or Tabbed Panels (Mobile) */}
      <div className="min-h-0 flex-1 p-1.5 sm:p-2">
        {(() => {
          const briefPanel = (
            <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
              <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2">
                <div className="no-scrollbar flex items-center gap-1 overflow-x-auto" role="tablist">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "overview"}
                      onClick={() => setLeftTab("overview")}
                      className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                        leftTab === "overview"
                          ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      <BookOpen className="h-3.5 w-3.5 text-[#c084fc]" />
                      Brief
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "codelab"}
                      onClick={() => setLeftTab("codelab")}
                      className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                        leftTab === "codelab"
                          ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      <Code2 className="h-3.5 w-3.5 text-[#38bdf8]" />
                      Code Spec
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "reference"}
                      onClick={() => setLeftTab("reference")}
                      className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                        leftTab === "reference"
                          ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      {refUnlocked ? (
                        <Unlock className="h-3.5 w-3.5 text-[var(--accept)]" />
                      ) : (
                        <Lock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                      )}
                      Reference
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "history"}
                      onClick={() => setLeftTab("history")}
                      className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                        leftTab === "history"
                          ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      <History className="h-3.5 w-3.5 text-[#ffa116]" />
                      History
                      {attempts.length + submissions.length > 0 && (
                        <span className="rounded-full bg-[var(--bg-surface-elevated)] px-1.5 font-mono text-[10px]">
                          {attempts.length + submissions.length}
                        </span>
                      )}
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={leftTab === "notes"}
                      onClick={() => setLeftTab("notes")}
                      className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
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
                    <span className="hidden shrink-0 items-center gap-1 pr-2 text-xs font-medium text-[var(--accept)] sm:flex">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Done
                    </span>
                  )}
                </div>

                {/* Left Body */}
                <div className="flex-1 overflow-y-auto p-3.5 sm:p-5">
                  {leftTab === "overview" && (
                    <div className="space-y-5">
                      {/* Title & Badges */}
                      <div>
                        <h1 className="text-lg font-bold tracking-tight text-[var(--text-primary)] sm:text-xl">
                          <span className="mr-2 font-mono text-base text-[var(--text-muted)]">
                            {problem.number}.
                          </span>
                          {problem.title}
                        </h1>

                        <div className="mt-3 flex flex-wrap items-center gap-2">
                          <DifficultyBadge difficulty={problem.difficulty} />
                          {problem.domains.map((d) => (
                            <span
                              key={d}
                              className={`rounded border px-2 py-0.5 font-mono text-[11px] font-semibold ${
                                DOMAIN_BADGE[d] ??
                                "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]"
                              }`}
                            >
                              {d}
                            </span>
                          ))}
                          {problem.solved_languages.map((l) => (
                            <LangMiniBadge key={l} language={l} />
                          ))}
                        </div>

                        {problem.topics.length > 0 && (
                          <div className="mt-3">
                            <button
                              type="button"
                              onClick={() => setShowTopics((v) => !v)}
                              className="flex cursor-pointer items-center gap-1 text-[11px] font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                            >
                              <Tag className="h-3 w-3" />
                              <span>Patterns ({problem.topics.length})</span>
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

                      {/* Scale & SLO KPI Spec Cards */}
                      {problem.scale_specs.length > 0 && (
                        <div className="grid gap-2.5 sm:grid-cols-3">
                          {problem.scale_specs.map((spec) => (
                            <div
                              key={spec.label}
                              className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3.5 py-2.5"
                            >
                              <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                                {spec.label}
                              </div>
                              <div className="mt-1 font-mono text-sm font-bold text-[#c084fc]">
                                {spec.value}
                              </div>
                              {spec.detail && (
                                <div className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
                                  {spec.detail}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}

                      {/* Crisp Problem Overview */}
                      <div className="problem-prose border-t border-[var(--border-default)] pt-4">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {problem.description_md}
                        </ReactMarkdown>
                      </div>

                      {/* Visual Mermaid Overview Flow Chart */}
                      {problem.mermaid_overview && (
                        <MermaidDiagram
                          chart={problem.mermaid_overview}
                          theme={theme}
                          title="System Flow & Context Diagram"
                        />
                      )}

                      {/* Structured Requirements Cards */}
                      <div className="grid gap-3 md:grid-cols-2">
                        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5">
                          <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-[#38bdf8]">
                            Functional Requirements
                          </h3>
                          <ul className="space-y-2 text-xs leading-relaxed text-[var(--text-primary)]">
                            {problem.requirements.functional.map((item, i) => (
                              <li key={i} className="flex items-start gap-2">
                                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#38bdf8]" />
                                <span className="problem-prose !text-xs !leading-relaxed">
                                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                    {item}
                                  </ReactMarkdown>
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>

                        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5">
                          <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-[var(--easy)]">
                            Non-Functional &amp; SLOs
                          </h3>
                          <ul className="space-y-2 text-xs leading-relaxed text-[var(--text-primary)]">
                            {problem.requirements.non_functional.map((item, i) => (
                              <li key={i} className="flex items-start gap-2">
                                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--easy)]" />
                                <span className="problem-prose !text-xs !leading-relaxed">
                                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                    {item}
                                  </ReactMarkdown>
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      </div>

                      {/* Core Focus Cards */}
                      {problem.core_focus.length > 0 && (
                        <div>
                          <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                            <Sparkles className="h-3.5 w-3.5 text-[#c084fc]" />
                            Core Architecture Focus
                          </h3>
                          <div className="grid gap-2.5 sm:grid-cols-2">
                            {problem.core_focus.map((cf, i) => (
                              <div
                                key={i}
                                className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
                              >
                                <div className="text-xs font-semibold text-[var(--text-primary)]">
                                  {cf.title}
                                </div>
                                <div className="problem-prose mt-1 !text-xs !leading-relaxed text-[var(--text-secondary)]">
                                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                    {cf.detail}
                                  </ReactMarkdown>
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Highlighted Curveball Callout */}
                      {problem.curveball_md && (
                        <div className="rounded-xl border border-[#ffa116]/45 bg-[#ffa116]/8 p-4">
                          <div className="mb-1.5 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#ffa116]">
                            <AlertTriangle className="h-4 w-4" />
                            Production Curveball
                          </div>
                          <div className="problem-prose !text-xs !leading-relaxed">
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                              {problem.curveball_md}
                            </ReactMarkdown>
                          </div>
                        </div>
                      )}

                      {/* Progressive Hints */}
                      {problem.hints.length > 0 && (
                        <div className="space-y-2 border-t border-[var(--border-default)] pt-4">
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-secondary)]">
                            <Lightbulb className="h-3.5 w-3.5 text-[#ffc01e]" />
                            Guided Hints
                          </div>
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
                                    setOpenHints((prev) => ({
                                      ...prev,
                                      [idx]: !prev[idx],
                                    }))
                                  }
                                  className="flex w-full cursor-pointer items-center justify-between px-3 py-2 text-left text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)]"
                                >
                                  <span>Hint {idx + 1}</span>
                                  <ChevronDown
                                    className={`h-3.5 w-3.5 text-[var(--text-muted)] transition-transform ${
                                      open ? "rotate-180" : ""
                                    }`}
                                  />
                                </button>
                                {open && (
                                  <div className="problem-prose border-t border-[var(--border-default)] px-3 py-2.5 !text-xs text-[var(--text-secondary)]">
                                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                      {hint}
                                    </ReactMarkdown>
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}

                  {/* CODE LAB SPEC TAB */}
                  {leftTab === "codelab" && (
                    <div className="space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#38bdf8]/35 bg-[#38bdf8]/10 p-3.5">
                        <div>
                          <div className="text-xs font-bold text-[#38bdf8]">
                            Hands-On 4-Language Component Lab
                          </div>
                          <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
                            Prototype the core system mechanism in Python, C, Rust, or
                            Java and verify against {problem.total_test_cases} local test
                            cases.
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => {
                            setStudioTab("code");
                            if (isMobile) setMobileTab("studio");
                          }}
                          className="cursor-pointer rounded-lg bg-[#38bdf8] px-3 py-1.5 text-xs font-semibold text-[#0b1924] hover:opacity-90"
                        >
                          Open Editor →
                        </button>
                      </div>

                      <div className="problem-prose">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {problem.code_prompt_md}
                        </ReactMarkdown>
                      </div>

                      {problem.sample_cases.length > 0 && (
                        <div className="space-y-3 border-t border-[var(--border-default)] pt-4">
                          <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                            Sample Test Cases
                          </h3>
                          {problem.sample_cases.map((sc, idx) => (
                            <div
                              key={sc.id}
                              className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
                            >
                              <div className="mb-2 text-xs font-semibold text-[var(--text-primary)]">
                                Sample {idx + 1}: {sc.case_name}
                              </div>
                              <div className="grid gap-2 sm:grid-cols-2">
                                <div>
                                  <div className="mb-1 text-[10px] font-semibold uppercase text-[var(--text-muted)]">
                                    Input (stdin)
                                  </div>
                                  <pre className="overflow-x-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2 font-mono text-[11px]">
                                    {sc.input_data}
                                  </pre>
                                </div>
                                <div>
                                  <div className="mb-1 text-[10px] font-semibold uppercase text-[var(--text-muted)]">
                                    Expected Output (stdout)
                                  </div>
                                  <pre className="overflow-x-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2 font-mono text-[11px]">
                                    {sc.expected_output}
                                  </pre>
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* REFERENCE ARCHITECTURE TAB (Spoiler-Gated) */}
                  {leftTab === "reference" && (
                    <div className="space-y-4">
                      {!refUnlocked ? (
                        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] px-6 py-10 text-center">
                          <Lock className="mx-auto mb-3 h-7 w-7 text-[#c084fc]" />
                          <h3 className="text-sm font-bold text-[var(--text-primary)]">
                            Reference Architecture &amp; Curveball Solution Hidden
                          </h3>
                          <p className="mx-auto mt-1.5 max-w-md text-xs text-[var(--text-secondary)]">
                            Sketch your diagram, outline your trade-offs, and check the
                            rubric first. Unlock when you are ready to compare your
                            design.
                          </p>
                          <button
                            type="button"
                            onClick={() => setRefUnlocked(true)}
                            className="mt-4 inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#a855f7] px-4 py-2 text-xs font-semibold text-white hover:opacity-90"
                          >
                            <Unlock className="h-3.5 w-3.5" />
                            Reveal Reference Solution
                          </button>
                        </div>
                      ) : (
                        <>
                          {problem.mermaid_reference && (
                            <MermaidDiagram
                              chart={problem.mermaid_reference}
                              theme={theme}
                              title="Reference Architecture & Failure Flow"
                            />
                          )}
                          <div className="problem-prose">
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                              {problem.reference_md}
                            </ReactMarkdown>
                          </div>
                        </>
                      )}
                    </div>
                  )}

                  {/* HISTORY TAB */}
                  {leftTab === "history" && (
                    <div className="space-y-3">
                      <div className="flex rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-0.5 text-xs">
                        <button
                          type="button"
                          onClick={() => setHistorySubTab("snapshots")}
                          className={`flex-1 cursor-pointer rounded-md py-1.5 font-medium ${
                            historySubTab === "snapshots"
                              ? "bg-[var(--bg-surface)] text-[#c084fc] shadow-xs"
                              : "text-[var(--text-secondary)]"
                          }`}
                        >
                          Design Snapshots ({attempts.length})
                        </button>
                        <button
                          type="button"
                          onClick={() => setHistorySubTab("code")}
                          className={`flex-1 cursor-pointer rounded-md py-1.5 font-medium ${
                            historySubTab === "code"
                              ? "bg-[var(--bg-surface)] text-[#38bdf8] shadow-xs"
                              : "text-[var(--text-secondary)]"
                          }`}
                        >
                          4-Lang Submissions ({submissions.length})
                        </button>
                      </div>

                      {historySubTab === "snapshots" ? (
                        attempts.length === 0 ? (
                          <p className="py-10 text-center text-xs text-[var(--text-muted)]">
                            No saved design snapshots yet. Click{" "}
                            <strong>Snapshot</strong> or <strong>Complete</strong> above.
                          </p>
                        ) : (
                          attempts.map((att) => (
                            <div
                              key={att.id}
                              className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <div className="flex items-center gap-2">
                                  <span
                                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                      att.completed
                                        ? "bg-[#2cbb5d]/15 text-[var(--accept)]"
                                        : "bg-[#ffc01e]/15 text-[var(--medium)]"
                                    }`}
                                  >
                                    {att.completed ? "Completed" : "Snapshot"}
                                  </span>
                                  <span className="text-xs font-semibold text-[var(--text-primary)]">
                                    {att.readiness}
                                  </span>
                                </div>
                                <span className="font-mono text-[11px] text-[var(--accept)]">
                                  {att.checked_count}/{att.total_checks} rubric
                                </span>
                              </div>
                              <div className="mt-1.5 flex items-center justify-between text-[11px] text-[var(--text-muted)]">
                                <span className="font-mono">
                                  {att.submitted_at} ·{" "}
                                  {formatDuration(att.duration_sec)}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => handleRestoreSnapshot(att)}
                                  className="cursor-pointer font-semibold text-[#c084fc] hover:underline"
                                >
                                  Restore
                                </button>
                              </div>
                            </div>
                          ))
                        )
                      ) : submissions.length === 0 ? (
                        <p className="py-10 text-center text-xs text-[var(--text-muted)]">
                          No 4-language code submissions yet. Open the{" "}
                          <strong>Code Lab</strong> tab to try Python, C, Rust, or Java!
                        </p>
                      ) : (
                        submissions.map((sub) => (
                          <button
                            key={sub.id}
                            type="button"
                            onClick={() => setSelectedSub(sub)}
                            className="flex w-full cursor-pointer items-center justify-between rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2.5 text-left text-xs transition-colors hover:bg-[var(--bg-surface-hover)]"
                          >
                            <div className="space-y-0.5">
                              <div className="flex items-center gap-2">
                                <VerdictText verdict={sub.status} />
                                <LangMiniBadge language={sub.language} />
                              </div>
                              <div className="font-mono text-[11px] text-[var(--text-muted)]">
                                {sub.passed_cases}/{sub.total_cases} cases ·{" "}
                                {sub.submitted_at}
                              </div>
                            </div>
                            <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[var(--text-secondary)]">
                              <Clock className="h-3 w-3 opacity-60" />
                              {sub.runtime_ms ?? 0} ms
                            </span>
                          </button>
                        ))
                      )}
                    </div>
                  )}

                  {/* NOTES TAB */}
                  {leftTab === "notes" && (
                    <div className="flex h-full flex-col gap-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-[var(--text-secondary)]">
                          Personal Design Notes (Markdown)
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="text-[11px] text-[var(--text-muted)]">
                            {notesState === "saving"
                              ? "Saving..."
                              : notesState === "dirty"
                              ? "Unsaved"
                              : "Saved"}
                          </span>
                          <button
                            type="button"
                            onClick={() => setNotesPreview((p) => !p)}
                            className="cursor-pointer rounded border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                          >
                            {notesPreview ? "Edit" : "Preview"}
                          </button>
                        </div>
                      </div>
                      {notesPreview ? (
                        <div className="problem-prose flex-1 overflow-y-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {notesMd || "*No notes yet.*"}
                          </ReactMarkdown>
                        </div>
                      ) : (
                        <textarea
                          value={notesMd}
                          onChange={(e) => handleNotesChange(e.target.value)}
                          placeholder="Jot down capacity numbers, edge cases, or interview follow-ups..."
                          className="min-h-[260px] flex-1 resize-none rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3 font-mono text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[#a855f7] focus:outline-none"
                        />
                      )}
                    </div>
                  )}
                </div>
              </div>
          );

          if (isMobile) {
            if (mobileTab === "canvas") {
              return (
                <div className="flex h-full flex-col gap-1.5">
                  <div className="grid shrink-0 grid-cols-2 gap-1 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-1 text-xs">
                    <button
                      type="button"
                      onClick={() => setMobileCanvasMode("diagram")}
                      className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-md py-1 font-semibold ${
                        mobileCanvasMode === "diagram"
                          ? "bg-[var(--bg-surface)] text-[#c084fc] shadow-xs"
                          : "text-[var(--text-secondary)]"
                      }`}
                    >
                      <Network className="h-3.5 w-3.5" />
                      Node-Arrow
                    </button>
                    <button
                      type="button"
                      onClick={() => setMobileCanvasMode("whiteboard")}
                      className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-md py-1 font-semibold ${
                        mobileCanvasMode === "whiteboard"
                          ? "bg-[var(--bg-surface)] text-[#ffa116] shadow-xs"
                          : "text-[var(--text-secondary)]"
                      }`}
                    >
                      <PenTool className="h-3.5 w-3.5" />
                      Whiteboard
                    </button>
                  </div>
                  <div className="min-h-0 flex-1">
                    {mobileCanvasMode === "diagram" ? (
                      <NodeArrowCanvas
                        value={diagramState}
                        onChange={handleDiagramChange}
                        starterDiagram={problem.starter_diagram}
                        theme={theme}
                      />
                    ) : (
                      <FreehandCanvas
                        value={whiteboardState}
                        onChange={handleWhiteboardChange}
                        theme={theme}
                      />
                    )}
                  </div>
                </div>
              );
            }
            if (mobileTab === "studio") return <div className="h-full">{studioSection}</div>;
            if (mobileTab === "results") return <div className="h-full">{sdConsoleWrap}</div>;
            return <div className="h-full">{briefPanel}</div>;
          }

          if (editorExpanded && studioTab === "code") {
            return (
              <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
                {codeLabBody}
              </div>
            );
          }

          return (
            <PanelGroup direction="horizontal" autoSaveId="4son-sd-workspace-h">
              {/* LEFT PANEL: Crisp, Legible Prompt + Visual Mermaid Charts */}
              <Panel defaultSize={45} minSize={28}>
                {briefPanel}
              </Panel>

              <PanelResizeHandle className="resize-handle-h" />

              {/* RIGHT PANEL: Togglable Visual Canvases + Multi-Mode Studio */}
              <Panel defaultSize={55} minSize={34}>
                {anyCanvasVisible ? (
                  <PanelGroup direction="vertical" autoSaveId="4son-sd-right-v">
                    <Panel defaultSize={50} minSize={24}>
                      {canvasesSection}
                    </Panel>
                    <PanelResizeHandle className="resize-handle-v" />
                    <Panel defaultSize={50} minSize={24}>
                      {studioSection}
                    </Panel>
                  </PanelGroup>
                ) : (
                  studioSection
                )}
              </Panel>
            </PanelGroup>
          );
        })()}
      </div>

      <SubmissionModal
        submission={selectedSub}
        onClose={() => setSelectedSub(null)}
      />
    </div>
  );
}

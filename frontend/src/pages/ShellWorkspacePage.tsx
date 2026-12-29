import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Editor, { type OnMount } from "@monaco-editor/react";
import type { editor as MonacoEditor } from "monaco-editor";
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
  FolderTree,
  GitBranch,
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
  Shield,
  Tag,
  Terminal,
  Timer,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { initOfflineMonaco } from "../lib/monaco";
import type {
  ShellProblemDetail,
  ShellSubmission,
  ShellTrack,
} from "../types/api";
import {
  DifficultyBadge,
  GradeModeBadge,
  SourceBadge,
  VerdictText,
} from "../components/Badges";
import {
  ShellConsolePanel,
  type EditableShellCase,
  type ShellConsoleResult,
} from "../components/ShellConsolePanel";
import { WorkspaceInspector } from "../components/WorkspaceInspector";
import { MobileCodeToolbar } from "../components/MobileCodeToolbar";
import { useToast } from "../components/Toast";
import { useIsMobile } from "../lib/useMediaQuery";

initOfflineMonaco();

const FONT_SIZES = [12, 13, 14, 15, 16, 18];

function formatDuration(sec: number): string {
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function ShellWorkspacePage({ track }: { track: ShellTrack }) {
  const { slug } = useParams<{ slug: string }>();
  const navigate = useNavigate();
  const { activeProfile, theme, shellToolchains, refreshProfiles } = useApp();
  const { notify } = useToast();

  const [problem, setProblem] = useState<ShellProblemDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [leftTab, setLeftTab] = useState<
    "description" | "workspace" | "submissions" | "notes"
  >("description");
  const [mobileTab, setMobileTab] = useState<"problem" | "script" | "console">("problem");
  const isMobile = useIsMobile();
  const [openHints, setOpenHints] = useState<Record<number, boolean>>({});
  const [showTopics, setShowTopics] = useState(true);
  const [editorExpanded, setEditorExpanded] = useState(false);

  const [code, setCode] = useState("");
  const [fontSizeIdx, setFontSizeIdx] = useState(2);
  const [draftState, setDraftState] = useState<"saved" | "saving" | "dirty">("saved");
  const [lastSandboxCmds, setLastSandboxCmds] = useState<string[]>([]);

  const [timerSec, setTimerSec] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);

  const [consoleTab, setConsoleTab] = useState<"testcase" | "result" | "sandbox">(
    "testcase"
  );
  const [cases, setCases] = useState<EditableShellCase[]>([]);
  const [consoleResult, setConsoleResult] = useState<ShellConsoleResult>(null);
  const [executing, setExecuting] = useState<"run" | "submit" | null>(null);

  const [submissions, setSubmissions] = useState<ShellSubmission[]>([]);
  const [selectedSub, setSelectedSub] = useState<ShellSubmission | null>(null);
  const [notesMd, setNotesMd] = useState("");
  const [notesPreview, setNotesPreview] = useState(false);
  const [notesState, setNotesState] = useState<"saved" | "saving" | "dirty">("saved");
  const [isBookmarked, setIsBookmarked] = useState(false);

  const draftTimerRef = useRef<number | null>(null);
  const notesTimerRef = useRef<number | null>(null);
  const editorRef = useRef<MonacoEditor.IStandaloneCodeEditor | null>(null);
  const runActionRef = useRef<() => void>(() => {});
  const submitActionRef = useRef<() => void>(() => {});

  const effectiveTrack: ShellTrack = problem?.track ?? track;
  const isGit = effectiveTrack === "git";
  const accent = isGit ? "#f97316" : "#22c55e";
  const basePath = isGit ? "/git" : "/bash";
  const TrackIcon = isGit ? GitBranch : Terminal;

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
    setLastSandboxCmds([]);
    setTimerSec(0);
    setTimerRunning(false);

    (async () => {
      try {
        const detail = await api.getShellProblemDetail(slug, activeProfile.id);
        if (cancelled) return;
        setProblem(detail);

        setCode(detail.draft_code !== null ? detail.draft_code : detail.starter_code);
        setDraftState("saved");
        setNotesMd(detail.notes_md);
        setNotesState("saved");
        setIsBookmarked(detail.is_bookmarked);

        setCases(
          detail.sample_cases.map((sc, i) => ({
            id: `shell-sample-${sc.id}`,
            sampleCaseId: sc.id,
            case_name: sc.case_name || `Case ${i + 1}`,
            stdin_data: sc.stdin_data ?? "",
            expected_stdout: sc.expected_stdout,
            files: sc.files,
            git: sc.git,
            isCustom: false,
          }))
        );

        if (detail.next_slug)
          api.prefetchShellProblemDetail(detail.next_slug, activeProfile.id);
        if (detail.prev_slug)
          api.prefetchShellProblemDetail(detail.prev_slug, activeProfile.id);

        const subs = await api.getShellSubmissions({
          profile_id: activeProfile.id,
          problem_id: detail.id,
          limit: 50,
        });
        if (!cancelled) setSubmissions(subs);
      } catch (err) {
        if (!cancelled) {
          setLoadError(
            err instanceof Error ? err.message : "Failed to load shell problem."
          );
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
    (nextCode: string) => {
      if (!activeProfile || !problem) return;
      setDraftState("dirty");
      if (draftTimerRef.current) window.clearTimeout(draftTimerRef.current);
      draftTimerRef.current = window.setTimeout(async () => {
        setDraftState("saving");
        try {
          await api.saveShellDraft({
            profile_id: activeProfile.id,
            problem_id: problem.id,
            code: nextCode,
          });
          setDraftState("saved");
        } catch {
          setDraftState("dirty");
        }
      }, 1200);
    },
    [activeProfile, problem]
  );

  const handleCodeChange = (val: string | undefined) => {
    const next = val ?? "";
    setCode(next);
    scheduleDraftSave(next);
  };

  const handleResetStarter = () => {
    if (!problem) return;
    setCode(problem.starter_code);
    scheduleDraftSave(problem.starter_code);
    notify("Editor reset to starter script", "info");
  };

  const handleAppendSandboxCommands = useCallback(
    (commands: string[]) => {
      if (commands.length === 0) {
        notify("Run commands in the Sandbox tab first", "info");
        return;
      }
      setLastSandboxCmds(commands);
      const joined = commands.join("\n") + "\n";
      setCode((prev) => {
        const trimmed = prev.trimEnd();
        const next = trimmed ? `${trimmed}\n${joined}` : joined;
        scheduleDraftSave(next);
        return next;
      });
      notify(
        `Appended ${commands.length} sandbox command${commands.length === 1 ? "" : "s"} to editor`,
        "success"
      );
    },
    [scheduleDraftSave, notify]
  );

  const handleNotesChange = (nextVal: string) => {
    setNotesMd(nextVal);
    if (!activeProfile || !problem) return;
    setNotesState("dirty");
    if (notesTimerRef.current) window.clearTimeout(notesTimerRef.current);
    notesTimerRef.current = window.setTimeout(async () => {
      setNotesState("saving");
      try {
        await api.saveShellNotes({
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
      await api.saveShellNotes({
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
    if (isMobile) setMobileTab("console");
    try {
      const hasCustom = cases.some((c) => c.isCustom);
      const res = await api.runShellCode({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        code,
        custom_cases: hasCustom
          ? cases.map((c) => ({
              case_name: c.case_name,
              sample_case_id: c.sampleCaseId,
              stdin_data: c.stdin_data || null,
            }))
          : undefined,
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
  }, [activeProfile, problem, executing, code, cases]);

  const handleSubmit = useCallback(async () => {
    if (!activeProfile || !problem || executing) return;
    setExecuting("submit");
    setConsoleTab("result");
    if (isMobile) setMobileTab("console");
    try {
      const res = await api.submitShellCode({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        code,
      });
      setConsoleResult({ kind: "submit", data: res });

      if (res.status === "Accepted") {
        setTimerRunning(false);
        notify(
          `${isGit ? "Git" : "Bash"} Accepted in ${res.runtime_ms}ms! Streak: ${res.current_streak}d`,
          "success"
        );
      } else {
        notify(
          `${res.status} (${res.passed_cases}/${res.total_cases} cases passed)`,
          "error"
        );
      }

      const [subs, refreshed] = await Promise.all([
        api.getShellSubmissions({
          profile_id: activeProfile.id,
          problem_id: problem.id,
          limit: 50,
        }),
        api.getShellProblemDetail(problem.slug, activeProfile.id, true),
      ]);
      setSubmissions(subs);
      setProblem((prev) =>
        prev ? { ...prev, status: refreshed.status } : refreshed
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
  }, [activeProfile, problem, executing, code, isGit, refreshProfiles, notify]);

  const handleSandboxReset = useCallback(async () => {
    if (!activeProfile || !problem) {
      throw new Error("Workspace not ready");
    }
    const res = await api.resetShellSandbox({
      profile_id: activeProfile.id,
      problem_id: problem.id,
    });
    setLastSandboxCmds(res.commands_history);
    return res;
  }, [activeProfile, problem]);

  const handleSandboxExec = useCallback(
    async (command: string) => {
      if (!activeProfile || !problem) {
        throw new Error("Workspace not ready");
      }
      const res = await api.execShellSandbox({
        profile_id: activeProfile.id,
        problem_id: problem.id,
        command,
      });
      setLastSandboxCmds(res.commands_history);
      return res;
    },
    [activeProfile, problem]
  );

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
        <Loader2 className="h-4 w-4 animate-spin" style={{ color: accent }} />
        <span>Loading {isGit ? "Git" : "Bash"} workspace...</span>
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
          to={basePath}
          className="inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold text-[#101814]"
          style={{ backgroundColor: accent }}
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to {isGit ? "Git" : "Bash"} Bank
        </Link>
      </div>
    );
  }

  const editorPanel = (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
      {/* Editor Toolbar */}
      <div className="flex h-10 shrink-0 items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex items-center gap-2">
          <span
            className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold"
            style={{
              borderColor: `${accent}55`,
              backgroundColor: `${accent}1e`,
              color: accent,
            }}
          >
            <TrackIcon className="h-3.5 w-3.5" />
            {isGit ? "Git CLI (Bash)" : "Bash Shell"}
          </span>
          <span className="hidden font-mono text-[11px] text-[var(--text-muted)] sm:inline">
            {shellToolchains?.sandbox_mode === "bubblewrap" ? "bwrap" : "rlimit"}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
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

          {!isMobile && (
            <>
              <div className="h-4 w-px bg-[var(--border-default)]" />

              <button
                type="button"
                onClick={() => handleAppendSandboxCommands(lastSandboxCmds)}
                title="Copy successful commands from Sandbox Explorer into editor"
                className="hidden cursor-pointer items-center gap-1 rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-1 text-[11px] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] lg:flex"
              >
                <Copy className="h-3 w-3" />
                <span>Copy Sandbox</span>
              </button>

              <div className="flex items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)]">
                <button
                  type="button"
                  onClick={() => setFontSizeIdx((i) => Math.max(0, i - 1))}
                  disabled={fontSizeIdx === 0}
                  aria-label="Decrease font size"
                  className="cursor-pointer px-1.5 py-1 text-[var(--text-secondary)] disabled:opacity-35"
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
                  aria-label="Increase font size"
                  className="cursor-pointer px-1.5 py-1 text-[var(--text-secondary)] disabled:opacity-35"
                >
                  <Plus className="h-3 w-3" />
                </button>
              </div>
            </>
          )}

          <button
            type="button"
            onClick={handleResetStarter}
            title="Reset editor to starter code"
            className="flex cursor-pointer items-center gap-1 rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-1 text-xs text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <Eraser className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Reset</span>
          </button>

          {!isMobile && (
            <button
              type="button"
              onClick={() => setEditorExpanded((v) => !v)}
              title={editorExpanded ? "Exit focus mode" : "Expand editor"}
              className="cursor-pointer rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              {editorExpanded ? (
                <Minimize2 className="h-3.5 w-3.5" />
              ) : (
                <Maximize2 className="h-3.5 w-3.5" />
              )}
            </button>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1">
        <Editor
          height="100%"
          language="shell"
          theme={theme === "oled" ? "4son-oled" : theme === "dark" ? "4son-dark" : "4son-light"}
          value={code}
          onChange={handleCodeChange}
          onMount={handleEditorMount}
          options={{
            fontSize: isMobile ? Math.min(FONT_SIZES[fontSizeIdx], 13) : FONT_SIZES[fontSizeIdx],
            fontFamily:
              '"JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 2,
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
          mode="shell"
          tabSize={2}
          onRun={() => void handleRun()}
          onSubmit={() => void handleSubmit()}
          executing={executing}
          accentColor={accent}
        />
      )}
    </div>
  );

  const consolePanel = (
    <div className="h-full overflow-hidden rounded-xl border border-[var(--border-default)]">
      <ShellConsolePanel
        track={effectiveTrack}
        gradeMode={problem.grade_mode}
        activeTab={consoleTab}
        onTabChange={setConsoleTab}
        cases={cases}
        onCasesChange={setCases}
        result={consoleResult}
        executing={executing}
        onSandboxReset={handleSandboxReset}
        onSandboxExec={handleSandboxExec}
        onSendHistoryToEditor={handleAppendSandboxCommands}
      />
    </div>
  );

  const descriptionPanel = (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)]">
      <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2">
        <div className="no-scrollbar flex items-center gap-1 overflow-x-auto" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={leftTab === "description"}
            onClick={() => setLeftTab("description")}
            className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium ${
              leftTab === "description"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <FileText className="h-3.5 w-3.5" style={{ color: accent }} />
            Description
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={leftTab === "workspace"}
            onClick={() => setLeftTab("workspace")}
            className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium ${
              leftTab === "workspace"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <FolderTree className="h-3.5 w-3.5 text-[#38bdf8]" />
            Workspace
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={leftTab === "submissions"}
            onClick={() => setLeftTab("submissions")}
            className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium ${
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
            className={`flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium ${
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
            Solved
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-3.5 sm:p-5">
        {leftTab === "description" && (
          <div className="space-y-5">
            <div>
              <h1 className="text-lg font-bold tracking-tight text-[var(--text-primary)] sm:text-xl">
                <span className="mr-2 font-mono text-base text-[var(--text-muted)]">
                  {problem.number}.
                </span>
                {problem.title}
              </h1>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <DifficultyBadge difficulty={problem.difficulty} />
                <SourceBadge source={problem.source} />
                <GradeModeBadge mode={problem.grade_mode} />
                <span className="font-mono text-[11px] text-[var(--text-muted)]">
                  {problem.total_test_cases} cases · {problem.time_limit_ms}ms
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

            <div className="problem-prose border-t border-[var(--border-default)] pt-4">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {problem.description_md}
              </ReactMarkdown>
            </div>

            {/* Examples */}
            {problem.examples.length > 0 && (
              <div className="space-y-3">
                {problem.examples.map((ex, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5 text-xs"
                  >
                    <div className="mb-2 font-semibold text-[var(--text-primary)]">
                      Example {idx + 1}
                    </div>
                    <div className="space-y-1.5 font-mono">
                      <div>
                        <span className="font-semibold text-[var(--text-muted)]">
                          Input:
                        </span>
                        <pre className="mt-0.5 whitespace-pre-wrap rounded bg-[var(--bg-code)] p-2 text-[11px] text-[var(--text-primary)]">
                          {ex.input}
                        </pre>
                      </div>
                      <div>
                        <span className="font-semibold text-[var(--text-muted)]">
                          Output:
                        </span>
                        <pre className="mt-0.5 whitespace-pre-wrap rounded bg-[var(--bg-code)] p-2 text-[11px] text-[var(--text-primary)]">
                          {ex.output}
                        </pre>
                      </div>
                    </div>
                    {ex.explanation && (
                      <p className="mt-2 text-xs text-[var(--text-secondary)]">
                        <strong>Explanation:</strong> {ex.explanation}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {/* Constraints & Forbidden Tool Rules */}
            {(problem.constraints_md ||
              (problem.constraints.forbidden_patterns?.length ?? 0) > 0) && (
              <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5">
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                  <Shield className="h-3.5 w-3.5 text-[#ffa116]" />
                  Constraints
                </div>
                {problem.constraints_md && (
                  <div className="problem-prose !text-xs">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {problem.constraints_md}
                    </ReactMarkdown>
                  </div>
                )}
                {(problem.constraints.forbidden_patterns?.length ?? 0) > 0 && (
                  <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="font-semibold text-[var(--medium)]">
                      Forbidden patterns:
                    </span>
                    {problem.constraints.forbidden_patterns!.map((p) => (
                      <code
                        key={p}
                        className="rounded border border-[var(--medium)]/30 bg-[var(--medium)]/10 px-1.5 py-0.5 font-mono text-[10px] text-[var(--medium)]"
                      >
                        {p}
                      </code>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Hints */}
            {problem.hints.length > 0 && (
              <div className="space-y-2 border-t border-[var(--border-default)] pt-4">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-secondary)]">
                  <Lightbulb className="h-3.5 w-3.5 text-[#ffc01e]" />
                  Hints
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

        {leftTab === "workspace" && (
          <WorkspaceInspector
            files={problem.initial_workspace.files}
            git={problem.initial_workspace.git}
            title="Sample Case 1 — Initial Workspace Snapshot"
          />
        )}

        {leftTab === "submissions" && (
          <div className="space-y-2.5">
            {submissions.length === 0 ? (
              <p className="py-12 text-center text-xs text-[var(--text-muted)]">
                No submissions yet for this problem.
              </p>
            ) : (
              submissions.map((sub) => (
                <button
                  key={sub.id}
                  type="button"
                  onClick={() => setSelectedSub(sub)}
                  className="flex w-full cursor-pointer items-center justify-between rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2.5 text-left text-xs hover:bg-[var(--bg-surface-hover)]"
                >
                  <div className="space-y-0.5">
                    <VerdictText verdict={sub.status} />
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

        {leftTab === "notes" && (
          <div className="flex h-full flex-col gap-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[var(--text-secondary)]">
                Personal Notes (Markdown)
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
                placeholder="Jot down flags, awk idioms, or git commands..."
                className="min-h-[260px] flex-1 resize-none rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3 font-mono text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
              />
            )}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex h-[calc(100dvh-var(--header-h))] flex-col overflow-hidden bg-[var(--bg-canvas)]">
      {/* Sticky Workspace Header */}
      <div className="flex h-11 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-3">
        <div className="flex min-w-0 items-center gap-1.5">
          <Link
            to={basePath}
            className="flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">
              {isGit ? "Git Bank" : "Bash Bank"}
            </span>
          </Link>

          <div className="mx-1 h-4 w-px bg-[var(--border-default)]" />

          <button
            type="button"
            disabled={!problem.prev_slug}
            onClick={() =>
              problem.prev_slug && navigate(`${basePath}/${problem.prev_slug}`)
            }
            aria-label="Previous problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-35"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            disabled={!problem.next_slug}
            onClick={() =>
              problem.next_slug && navigate(`${basePath}/${problem.next_slug}`)
            }
            aria-label="Next problem"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-35"
          >
            <ChevronRight className="h-4 w-4" />
          </button>

          <span className="hidden truncate pl-1 text-xs font-medium text-[var(--text-secondary)] md:inline">
            <span className="font-mono text-[var(--text-muted)]">
              {isGit ? "GIT" : "BASH"} #{problem.number}.
            </span>{" "}
            {problem.title}
          </span>
        </div>

        {/* Sticky Run & Submit */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={executing !== null}
            title="Run sample cases (Ctrl+')"
            className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)] disabled:opacity-50"
          >
            {executing === "run" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" style={{ color: accent }} />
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
            title="Submit against all test cases (Ctrl+Enter)"
            className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#2cbb5d] px-3.5 py-1.5 text-xs font-semibold text-[#0d1f13] hover:opacity-90 disabled:opacity-50"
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

        {/* Timer & Bookmark */}
        <div className="flex items-center gap-1.5">
          <div className="hidden items-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] sm:flex">
            <button
              type="button"
              onClick={() => setTimerRunning((r) => !r)}
              aria-label={timerRunning ? "Pause timer" : "Start timer"}
              className="flex cursor-pointer items-center gap-1.5 px-2 py-1 font-mono text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              style={timerRunning ? { color: accent } : undefined}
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
            aria-label={isBookmarked ? "Remove bookmark" : "Bookmark problem"}
            className={`flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-xs font-medium ${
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

      {/* Mobile Workspace Tabs (replaces split panes on <768px) */}
      {isMobile && (
        <div
          className="grid shrink-0 grid-cols-3 border-b border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-1.5"
          role="tablist"
          aria-label="Shell workspace tabs"
        >
          {(
            [
              { id: "problem", label: "Problem" },
              { id: "script", label: isGit ? "Commands" : "Script" },
              { id: "console", label: "Console" },
            ] as const
          ).map((tab) => {
            const active = mobileTab === tab.id;
            const hasResultDot = tab.id === "console" && consoleResult !== null && !executing;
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
                className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-semibold transition-colors ${
                  active
                    ? "text-[var(--text-primary)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
                style={active ? { backgroundColor: `${accent}24`, color: accent } : undefined}
              >
                <span>{tab.label}</span>
                {tab.id === "console" && executing && (
                  <Loader2 className="h-3 w-3 animate-spin" style={{ color: accent }} />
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

      {/* Main Split-Pane Layout (Desktop) or Tabbed Panels (Mobile) */}
      <div className="min-h-0 flex-1 p-1.5 sm:p-2">
        {isMobile ? (
          <div className="h-full">
            {mobileTab === "problem"
              ? descriptionPanel
              : mobileTab === "script"
              ? editorPanel
              : consolePanel}
          </div>
        ) : editorExpanded ? (
          <PanelGroup direction="vertical" autoSaveId={`4son-${track}-focus-v`}>
            <Panel defaultSize={62} minSize={28}>
              {editorPanel}
            </Panel>
            <PanelResizeHandle className="resize-handle-v" />
            <Panel defaultSize={38} minSize={18}>
              {consolePanel}
            </Panel>
          </PanelGroup>
        ) : (
          <PanelGroup direction="horizontal" autoSaveId={`4son-${track}-workspace-h`}>
            {/* LEFT PANEL */}
            <Panel defaultSize={46} minSize={26}>
              {descriptionPanel}
            </Panel>

            <PanelResizeHandle className="resize-handle-h" />

            {/* RIGHT PANEL */}
            <Panel defaultSize={54} minSize={30}>
              <PanelGroup direction="vertical" autoSaveId={`4son-${track}-right-v`}>
                <Panel defaultSize={55} minSize={24}>
                  {editorPanel}
                </Panel>
                <PanelResizeHandle className="resize-handle-v" />
                <Panel defaultSize={45} minSize={20}>
                  {consolePanel}
                </Panel>
              </PanelGroup>
            </Panel>
          </PanelGroup>
        )}
      </div>

      {/* Submission Code Preview Modal */}
      {selectedSub && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          onClick={() => setSelectedSub(null)}
        >
          <div
            className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-xl border border-[var(--border-strong)] bg-[var(--bg-surface)] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-4 py-3">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <VerdictText verdict={selectedSub.status} />
                <span className="font-mono text-[var(--text-muted)]">
                  {selectedSub.passed_cases}/{selectedSub.total_cases} ·{" "}
                  {selectedSub.runtime_ms ?? 0} ms · {selectedSub.submitted_at}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setSelectedSub(null)}
                className="cursor-pointer rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <pre className="flex-1 overflow-auto bg-[var(--bg-code)] p-4 font-mono text-xs text-[var(--text-primary)]">
              {selectedSub.code}
            </pre>
            <div className="flex justify-end gap-2 border-t border-[var(--border-default)] bg-[var(--bg-subtle)] px-4 py-2.5">
              <button
                type="button"
                onClick={() => {
                  setCode(selectedSub.code);
                  scheduleDraftSave(selectedSub.code);
                  setSelectedSub(null);
                  if (isMobile) setMobileTab("script");
                  notify("Loaded submitted script into editor", "info");
                }}
                className="cursor-pointer rounded-lg px-3 py-1.5 text-xs font-semibold text-[#101814]"
                style={{ backgroundColor: accent }}
              >
                Load into Editor
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

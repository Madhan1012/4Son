import { memo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  FlaskConical,
  GitBranch,
  Loader2,
  Plus,
  RotateCcw,
  Send,
  ShieldAlert,
  Terminal,
  X,
  XCircle,
} from "lucide-react";
import type {
  GitSnapshot,
  SandboxExecResponse,
  SandboxResetResponse,
  ShellCaseResult,
  ShellGradeMode,
  ShellRunResponse,
  ShellSubmitResponse,
  ShellTrack,
  WorkspaceFileEntry,
} from "../types/api";
import { VerdictText } from "./Badges";
import { WorkspaceInspector } from "./WorkspaceInspector";

export interface EditableShellCase {
  id: string;
  sampleCaseId: number | null;
  case_name: string;
  stdin_data: string;
  expected_stdout: string | null;
  files: WorkspaceFileEntry[];
  git: GitSnapshot | null;
  isCustom: boolean;
}

export type ShellConsoleResult =
  | { kind: "run"; data: ShellRunResponse }
  | { kind: "submit"; data: ShellSubmitResponse }
  | { kind: "error"; message: string }
  | null;

interface SandboxLogEntry {
  id: string;
  command: string;
  stdout: string;
  stderr: string;
  exit_code: number;
  timed_out: boolean;
}

interface ShellConsolePanelProps {
  track: ShellTrack;
  gradeMode: ShellGradeMode;
  activeTab: "testcase" | "result" | "sandbox";
  onTabChange: (tab: "testcase" | "result" | "sandbox") => void;
  cases: EditableShellCase[];
  onCasesChange: (cases: EditableShellCase[]) => void;
  result: ShellConsoleResult;
  executing: "run" | "submit" | null;
  onSandboxReset: () => Promise<SandboxResetResponse>;
  onSandboxExec: (command: string) => Promise<SandboxExecResponse>;
  onSendHistoryToEditor: (commands: string[]) => void;
}

function StdoutDiffBlock({
  actual,
  expected,
  failed,
}: {
  actual: string;
  expected: string | null;
  failed: boolean;
}) {
  if (!failed || expected === null) {
    return (
      <pre className="max-h-36 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--text-primary)]">
        {actual || "(empty)"}
      </pre>
    );
  }
  const actualLines = (actual || "").split("\n");
  const expectedLines = (expected || "").split("\n");
  return (
    <pre className="max-h-36 overflow-auto rounded-lg border border-[var(--hard)]/30 bg-[var(--bg-code)] p-2 font-mono text-xs">
      {actual === "" ? (
        <span className="px-1 text-[var(--hard)]">(empty)</span>
      ) : (
        actualLines.map((line, i) => {
          const exp = expectedLines[i];
          const mismatch = exp === undefined || line.trimEnd() !== exp.trimEnd();
          return (
            <div
              key={i}
              className={`rounded px-1 ${
                mismatch
                  ? "bg-[var(--hard)]/15 text-[var(--hard)]"
                  : "text-[var(--text-primary)]"
              }`}
            >
              {line || " "}
            </div>
          );
        })
      )}
    </pre>
  );
}

function CaseDetailView({
  c,
  track,
  gradeMode,
}: {
  c: ShellCaseResult;
  track: ShellTrack;
  gradeMode: ShellGradeMode;
}) {
  const showStdout =
    gradeMode === "stdout" ||
    gradeMode === "both" ||
    c.actual_stdout.length > 0 ||
    c.expected_stdout !== null;

  return (
    <div className="space-y-3 text-xs">
      {c.verify_message && c.status !== "Accepted" && (
        <div className="flex items-start gap-2 rounded-lg border border-[var(--hard)]/35 bg-[var(--hard)]/10 p-2.5 text-xs text-[var(--hard)]">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <div className="min-w-0">
            <div className="font-semibold">Verification Feedback</div>
            <pre className="mt-0.5 whitespace-pre-wrap font-mono text-[11px]">
              {c.verify_message}
            </pre>
          </div>
        </div>
      )}

      {c.stderr && (
        <div>
          <div className="mb-1 text-[11px] font-medium text-[var(--hard)]">
            stderr (exit {c.exit_code})
          </div>
          <pre className="max-h-28 overflow-auto rounded-lg border border-[var(--hard)]/30 bg-[var(--bg-code)] p-2.5 font-mono text-[11px] text-[var(--hard)]">
            {c.stderr}
          </pre>
        </div>
      )}

      {showStdout && (
        <div className={c.expected_stdout !== null ? "grid gap-2.5 sm:grid-cols-2" : ""}>
          <div>
            <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
              Your stdout
            </div>
            <StdoutDiffBlock
              actual={c.actual_stdout}
              expected={c.expected_stdout}
              failed={c.status !== "Accepted"}
            />
          </div>
          {c.expected_stdout !== null && (
            <div>
              <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                Expected stdout
              </div>
              <pre className="max-h-36 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--accept)]">
                {c.expected_stdout || "(empty)"}
              </pre>
            </div>
          )}
        </div>
      )}

      {/* Side-by-side Git Before vs After Commit Graph & Status */}
      {track === "git" && (c.git_before || c.git_after) && (
        <div className="grid gap-2.5 md:grid-cols-2">
          <div className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-2.5">
            <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-[var(--text-secondary)]">
              <GitBranch className="h-3 w-3" />
              Before (Initial Repo)
            </div>
            {c.git_before?.graph && (
              <pre className="mb-1.5 max-h-32 overflow-auto rounded bg-[var(--bg-code)] p-2 font-mono text-[10.5px] text-[var(--text-secondary)]">
                {c.git_before.graph}
              </pre>
            )}
            <pre className="max-h-24 overflow-auto rounded bg-[var(--bg-code)] p-2 font-mono text-[10.5px] text-[var(--text-muted)]">
              {c.git_before?.status || "(uninitialized)"}
            </pre>
          </div>

          <div className="rounded-lg border border-[#f97316]/35 bg-[var(--bg-subtle)] p-2.5">
            <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-[#f97316]">
              <GitBranch className="h-3 w-3" />
              After (Your Commands)
            </div>
            {c.git_after?.graph && (
              <pre className="mb-1.5 max-h-32 overflow-auto rounded bg-[var(--bg-code)] p-2 font-mono text-[10.5px] text-[var(--text-primary)]">
                {c.git_after.graph}
              </pre>
            )}
            <pre className="max-h-24 overflow-auto rounded bg-[var(--bg-code)] p-2 font-mono text-[10.5px] text-[var(--text-secondary)]">
              {c.git_after?.status || "(clean)"}
            </pre>
          </div>
        </div>
      )}

      {/* Workspace Files After */}
      {c.files_after && (gradeMode === "workspace" || gradeMode === "both") && (
        <WorkspaceInspector
          files={c.files_after}
          title="Workspace After Execution"
          compact
        />
      )}
    </div>
  );
}

export const ShellConsolePanel = memo(function ShellConsolePanel({
  track,
  gradeMode,
  activeTab,
  onTabChange,
  cases,
  onCasesChange,
  result,
  executing,
  onSandboxReset,
  onSandboxExec,
  onSendHistoryToEditor,
}: ShellConsolePanelProps) {
  const [selectedCaseIdx, setSelectedCaseIdx] = useState(0);
  const [selectedResultIdx, setSelectedResultIdx] = useState(0);

  // Sandbox terminal state
  const [cmdInput, setCmdInput] = useState("");
  const [sandboxRunning, setSandboxRunning] = useState(false);
  const [sandboxLogs, setSandboxLogs] = useState<SandboxLogEntry[]>([]);
  const [sandboxHistory, setSandboxHistory] = useState<string[]>([]);
  const [sandboxFiles, setSandboxFiles] = useState<WorkspaceFileEntry[] | null>(null);
  const [sandboxGit, setSandboxGit] = useState<GitSnapshot | null>(null);
  const [showSandboxState, setShowSandboxState] = useState(false);
  const sandboxInputRef = useRef<HTMLInputElement>(null);

  const accentHex = track === "git" ? "#f97316" : "#22c55e";
  const safeCaseIdx = Math.min(selectedCaseIdx, Math.max(0, cases.length - 1));
  const currentCase = cases[safeCaseIdx];

  const handleAddCustomCase = () => {
    const base = cases[0];
    const nextIdx = cases.length + 1;
    const nextCases: EditableShellCase[] = [
      ...cases,
      {
        id: `custom-shell-${Date.now()}`,
        sampleCaseId: base?.sampleCaseId ?? null,
        case_name: `Custom ${nextIdx}`,
        stdin_data: base?.stdin_data ?? "",
        expected_stdout: null,
        files: base?.files ?? [],
        git: base?.git ?? null,
        isCustom: true,
      },
    ];
    onCasesChange(nextCases);
    setSelectedCaseIdx(nextCases.length - 1);
  };

  const handleSandboxResetClick = async () => {
    setSandboxRunning(true);
    try {
      const res = await onSandboxReset();
      setSandboxLogs([]);
      setSandboxHistory(res.commands_history);
      setSandboxFiles(res.workspace_snapshot);
      setSandboxGit(res.git_snapshot);
    } finally {
      setSandboxRunning(false);
      sandboxInputRef.current?.focus();
    }
  };

  const handleSandboxSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cmd = cmdInput.trim();
    if (!cmd || sandboxRunning) return;
    setSandboxRunning(true);
    setCmdInput("");
    try {
      const res = await onSandboxExec(cmd);
      setSandboxLogs((prev) => [
        ...prev,
        {
          id: `sb-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
          command: cmd,
          stdout: res.stdout,
          stderr: res.stderr,
          exit_code: res.exit_code,
          timed_out: res.timed_out,
        },
      ]);
      setSandboxHistory(res.commands_history);
      setSandboxFiles(res.workspace_snapshot);
      setSandboxGit(res.git_snapshot);
    } catch (err) {
      setSandboxLogs((prev) => [
        ...prev,
        {
          id: `sb-err-${Date.now()}`,
          command: cmd,
          stdout: "",
          stderr: err instanceof Error ? err.message : "Sandbox execution error",
          exit_code: 1,
          timed_out: false,
        },
      ]);
    } finally {
      setSandboxRunning(false);
      window.setTimeout(() => sandboxInputRef.current?.focus(), 10);
    }
  };

  return (
    <div className="flex h-full flex-col bg-[var(--bg-surface)]">
      {/* Console Tab Header */}
      <div className="flex min-h-10 shrink-0 flex-wrap items-center justify-between gap-1.5 border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1.5 sm:px-3">
        <div className="flex items-center gap-1" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "testcase"}
            onClick={() => onTabChange("testcase")}
            className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium transition-colors sm:px-2.5 ${
              activeTab === "testcase"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <FlaskConical className="h-3.5 w-3.5" style={{ color: accentHex }} />
            Testcase
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "result"}
            onClick={() => onTabChange("result")}
            className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium transition-colors sm:px-2.5 ${
              activeTab === "result"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accept)]" />
            Result
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "sandbox"}
            onClick={() => onTabChange("sandbox")}
            className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium transition-colors sm:px-2.5 ${
              activeTab === "sandbox"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Terminal className="h-3.5 w-3.5 text-[#38bdf8]" />
            Sandbox
            {sandboxHistory.length > 0 && (
              <span className="rounded-full bg-[var(--bg-surface-elevated)] px-1.5 font-mono text-[10px]">
                {sandboxHistory.length}
              </span>
            )}
          </button>
        </div>

        {activeTab === "sandbox" && (
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowSandboxState((s) => !s)}
              className="cursor-pointer rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              {showSandboxState ? "Hide State" : "State"}
            </button>
            <button
              type="button"
              onClick={() => void handleSandboxResetClick()}
              disabled={sandboxRunning}
              className="flex cursor-pointer items-center gap-1 rounded border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)] disabled:opacity-50"
            >
              <RotateCcw className="h-3 w-3" />
              Reset
            </button>
            <button
              type="button"
              disabled={sandboxHistory.length === 0}
              onClick={() => onSendHistoryToEditor(sandboxHistory)}
              className="flex cursor-pointer items-center gap-1 rounded bg-[#22c55e]/20 px-2 py-0.5 text-[11px] font-semibold text-[#22c55e] hover:bg-[#22c55e]/30 disabled:opacity-40"
            >
              <ArrowUpRight className="h-3 w-3" />
              <span className="hidden sm:inline">Send History to Editor</span>
              <span className="sm:hidden">To Editor</span>
            </button>
          </div>
        )}
      </div>

      {/* Console Body */}
      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        {/* TESTCASE TAB */}
        {activeTab === "testcase" && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-1.5">
              {cases.map((c, idx) => (
                <div
                  key={c.id}
                  className={`flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                    idx === safeCaseIdx
                      ? "border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                      : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setSelectedCaseIdx(idx)}
                    className="cursor-pointer"
                  >
                    {c.case_name}
                  </button>
                  {c.isCustom && (
                    <button
                      type="button"
                      onClick={() => {
                        const filtered = cases.filter((_, i) => i !== idx);
                        onCasesChange(filtered);
                        setSelectedCaseIdx(Math.max(0, idx - 1));
                      }}
                      aria-label="Remove custom case"
                      className="cursor-pointer text-[var(--text-muted)] hover:text-[var(--hard)]"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  )}
                </div>
              ))}
              <button
                type="button"
                onClick={handleAddCustomCase}
                className="flex cursor-pointer items-center gap-1 rounded-lg border border-dashed border-[var(--border-strong)] px-2 py-1 text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                <Plus className="h-3 w-3" />
                Custom stdin
              </button>
            </div>

            {currentCase && (
              <div className="space-y-3">
                {(currentCase.isCustom || currentCase.stdin_data !== "") && (
                  <div>
                    <label className="mb-1 block text-[11px] font-medium text-[var(--text-muted)]">
                      stdin (optional)
                    </label>
                    <textarea
                      value={currentCase.stdin_data}
                      onChange={(e) => {
                        const next = cases.map((c, i) =>
                          i === safeCaseIdx
                            ? { ...c, stdin_data: e.target.value, isCustom: true }
                            : c
                        );
                        onCasesChange(next);
                      }}
                      rows={3}
                      placeholder="Optional stdin piped into your script..."
                      className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2 font-mono text-xs text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
                    />
                  </div>
                )}

                {currentCase.expected_stdout !== null && (
                  <div>
                    <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                      Expected stdout
                    </div>
                    <pre className="max-h-28 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--text-primary)]">
                      {currentCase.expected_stdout}
                    </pre>
                  </div>
                )}

                <WorkspaceInspector
                  files={currentCase.files}
                  git={currentCase.git}
                  title="Seeded Workspace Snapshot"
                  compact
                />
              </div>
            )}
          </div>
        )}

        {/* TEST RESULT TAB */}
        {activeTab === "result" && (
          <div>
            {executing ? (
              <div className="flex items-center justify-center gap-2 py-10 text-xs text-[var(--text-muted)]">
                <Loader2 className="h-4 w-4 animate-spin" style={{ color: accentHex }} />
                <span>
                  {executing === "submit"
                    ? "Running sandboxed judge against all test cases..."
                    : "Running sample cases in isolated workspace..."}
                </span>
              </div>
            ) : !result ? (
              <div className="py-10 text-center text-xs text-[var(--text-muted)]">
                Press <strong>Run</strong> (<kbd className="font-mono">Ctrl+&apos;</kbd>)
                to test sample cases or <strong>Submit</strong> (
                <kbd className="font-mono">Ctrl+↵</kbd>) to grade all cases.
              </div>
            ) : result.kind === "error" ? (
              <div className="rounded-lg border border-[var(--hard)]/40 bg-[var(--hard)]/10 p-3 text-xs text-[var(--hard)]">
                {result.message}
              </div>
            ) : result.kind === "run" ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2">
                  <div className="flex items-center gap-2 text-sm">
                    {result.data.status === "Accepted" ? (
                      <CheckCircle2 className="h-4 w-4 text-[var(--accept)]" />
                    ) : result.data.status === "Constraint Violation" ? (
                      <ShieldAlert className="h-4 w-4 text-[var(--medium)]" />
                    ) : (
                      <XCircle className="h-4 w-4 text-[var(--hard)]" />
                    )}
                    <VerdictText verdict={result.data.status} />
                  </div>
                  <div className="flex items-center gap-3 font-mono text-xs text-[var(--text-secondary)]">
                    <span>
                      {result.data.passed_cases}/{result.data.total_cases} passed
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3 opacity-70" />
                      {result.data.runtime_ms} ms
                    </span>
                  </div>
                </div>

                {result.data.status === "Constraint Violation" &&
                  result.data.error_output && (
                    <div className="rounded-lg border border-[var(--medium)]/40 bg-[var(--medium)]/10 p-3 font-mono text-xs text-[var(--medium)]">
                      {result.data.error_output}
                    </div>
                  )}

                {result.data.cases.length > 0 && (
                  <>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {result.data.cases.map((c, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => setSelectedResultIdx(idx)}
                          className={`flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                            idx ===
                            Math.min(selectedResultIdx, result.data.cases.length - 1)
                              ? "border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                              : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]"
                          }`}
                        >
                          <span
                            className={`h-2 w-2 rounded-full ${
                              c.status === "Accepted"
                                ? "bg-[var(--accept)]"
                                : "bg-[var(--hard)]"
                            }`}
                          />
                          {c.case_name}
                        </button>
                      ))}
                    </div>

                    <CaseDetailView
                      c={
                        result.data.cases[
                          Math.min(selectedResultIdx, result.data.cases.length - 1)
                        ]
                      }
                      track={track}
                      gradeMode={gradeMode}
                    />
                  </>
                )}
              </div>
            ) : (
              /* Submit result */
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2.5">
                  <div className="flex items-center gap-2 text-sm">
                    {result.data.status === "Accepted" ? (
                      <CheckCircle2 className="h-4 w-4 text-[var(--accept)]" />
                    ) : result.data.status === "Constraint Violation" ? (
                      <ShieldAlert className="h-4 w-4 text-[var(--medium)]" />
                    ) : (
                      <XCircle className="h-4 w-4 text-[var(--hard)]" />
                    )}
                    <VerdictText verdict={result.data.status} />
                  </div>
                  <div className="flex items-center gap-3 font-mono text-xs text-[var(--text-secondary)]">
                    <span>
                      {result.data.passed_cases}/{result.data.total_cases} cases passed
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3 opacity-70" />
                      {result.data.runtime_ms} ms
                    </span>
                  </div>
                </div>

                {result.data.status === "Accepted" ? (
                  <div className="rounded-lg border border-[var(--accept)]/35 bg-[var(--accept)]/10 p-3 text-xs text-[var(--accept)]">
                    All {result.data.total_cases} sandboxed test cases passed! Current
                    streak: <strong>{result.data.current_streak}d</strong>.
                  </div>
                ) : result.data.failed_case ? (
                  <CaseDetailView
                    c={result.data.failed_case}
                    track={track}
                    gradeMode={gradeMode}
                  />
                ) : result.data.error_output ? (
                  <pre className="whitespace-pre-wrap rounded-lg border border-[var(--medium)]/40 bg-[var(--medium)]/10 p-3 font-mono text-xs text-[var(--medium)]">
                    {result.data.error_output}
                  </pre>
                ) : null}
              </div>
            )}
          </div>
        )}

        {/* INTERACTIVE SANDBOX EXPLORER TAB */}
        {activeTab === "sandbox" && (
          <div className="flex h-full flex-col gap-2.5">
            <form onSubmit={handleSandboxSubmit} className="flex items-center gap-2">
              <div className="flex flex-1 items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] px-2.5 py-1.5 font-mono text-xs">
                <span className="font-bold" style={{ color: accentHex }}>
                  $
                </span>
                <input
                  ref={sandboxInputRef}
                  type="text"
                  value={cmdInput}
                  onChange={(e) => setCmdInput(e.target.value)}
                  disabled={sandboxRunning}
                  placeholder={
                    track === "git"
                      ? "Try: git status, git log --all --graph --oneline, ls -la..."
                      : "Try: ls -la, head -n 5 access.log, awk '...' access.log..."
                  }
                  className="flex-1 bg-transparent text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={sandboxRunning || !cmdInput.trim()}
                className="flex cursor-pointer items-center gap-1 rounded-lg bg-[#38bdf8] px-3 py-1.5 text-xs font-semibold text-[#0b1924] hover:opacity-90 disabled:opacity-45"
              >
                {sandboxRunning ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Send className="h-3.5 w-3.5" />
                )}
                Exec
              </button>
            </form>

            {showSandboxState && sandboxFiles && (
              <WorkspaceInspector
                files={sandboxFiles}
                git={sandboxGit}
                title="Live Sandbox State"
                compact
              />
            )}

            <div className="flex-1 space-y-2 overflow-y-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-[11px]">
              {sandboxLogs.length === 0 ? (
                <div className="py-4 text-center text-[var(--text-muted)]">
                  Explore Sample Case 1 inside an isolated sandbox. Successful commands
                  are tracked so you can click <strong>Send History to Editor</strong>.
                </div>
              ) : (
                sandboxLogs.map((entry) => (
                  <div
                    key={entry.id}
                    className="border-b border-[var(--border-default)] pb-2 last:border-b-0 last:pb-0"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <span className="mr-1.5 font-bold" style={{ color: accentHex }}>
                          $
                        </span>
                        <span className="font-semibold text-[var(--text-primary)]">
                          {entry.command}
                        </span>
                      </div>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] ${
                          entry.exit_code === 0
                            ? "bg-[var(--accept)]/15 text-[var(--accept)]"
                            : "bg-[var(--hard)]/15 text-[var(--hard)]"
                        }`}
                      >
                        exit {entry.exit_code}
                      </span>
                    </div>
                    {entry.stdout && (
                      <pre className="mt-1 whitespace-pre-wrap text-[var(--text-secondary)]">
                        {entry.stdout}
                      </pre>
                    )}
                    {entry.stderr && (
                      <pre className="mt-1 whitespace-pre-wrap text-[var(--hard)]">
                        {entry.stderr}
                      </pre>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
});

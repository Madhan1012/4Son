import { memo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FlaskConical,
  Loader2,
  Plus,
  Terminal,
  X,
  XCircle,
} from "lucide-react";
import type { RunResponse, SubmitResponse } from "../types/api";
import { VerdictText } from "./Badges";

export interface EditableCase {
  id: string;
  label: string;
  input_data: string;
  expected_output: string | null;
  isCustom: boolean;
}

export type ConsoleResult =
  | { kind: "run"; data: RunResponse }
  | { kind: "submit"; data: SubmitResponse }
  | { kind: "error"; message: string }
  | null;

interface ConsolePanelProps {
  activeTab: "testcase" | "result";
  onTabChange: (tab: "testcase" | "result") => void;
  cases: EditableCase[];
  onCasesChange: (cases: EditableCase[]) => void;
  result: ConsoleResult;
  executing: "run" | "submit" | null;
  onAddFailedCaseToCustom: (input: string, expected: string) => void;
}

function DiffOutputBlock({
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
      <pre
        className={`max-h-36 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs ${
          failed ? "text-[var(--hard)]" : "text-[var(--text-primary)]"
        }`}
      >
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

export const ConsolePanel = memo(function ConsolePanel({
  activeTab,
  onTabChange,
  cases,
  onCasesChange,
  result,
  executing,
  onAddFailedCaseToCustom,
}: ConsolePanelProps) {
  const [selectedCaseIdx, setSelectedCaseIdx] = useState(0);
  const [selectedResultIdx, setSelectedResultIdx] = useState(0);

  const safeCaseIdx = Math.min(selectedCaseIdx, Math.max(0, cases.length - 1));
  const currentCase = cases[safeCaseIdx];

  const handleAddCase = () => {
    const templateInput = cases[0]?.input_data ?? "";
    const nextIdx = cases.length + 1;
    const nextCases: EditableCase[] = [
      ...cases,
      {
        id: `custom-${Date.now()}`,
        label: `Case ${nextIdx}`,
        input_data: templateInput,
        expected_output: null,
        isCustom: true,
      },
    ];
    onCasesChange(nextCases);
    setSelectedCaseIdx(nextCases.length - 1);
  };

  const handleRemoveCase = (idx: number) => {
    if (cases.length <= 1) return;
    const next = cases.filter((_, i) => i !== idx);
    onCasesChange(next);
    setSelectedCaseIdx(Math.max(0, Math.min(safeCaseIdx, next.length - 1)));
  };

  const handleUpdateCase = (field: "input_data" | "expected_output", value: string) => {
    const next = cases.map((c, idx) => {
      if (idx !== safeCaseIdx) return c;
      if (field === "expected_output") {
        return { ...c, expected_output: value === "" && c.isCustom ? null : value };
      }
      return { ...c, input_data: value };
    });
    onCasesChange(next);
  };

  return (
    <div className="flex h-full flex-col bg-[var(--bg-surface)]">
      {/* Console Tab Bar */}
      <div className="flex h-9 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2">
        <div className="flex items-center gap-1" role="tablist" aria-label="Console tabs">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "testcase"}
            onClick={() => onTabChange("testcase")}
            className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
              activeTab === "testcase"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accept)]" />
            <span>Testcase</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "result"}
            onClick={() => onTabChange("result")}
            className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
              activeTab === "result"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Terminal className="h-3.5 w-3.5 text-[#ffa116]" />
            <span>Test Result</span>
            {executing && <Loader2 className="h-3 w-3 animate-spin text-[#ffa116]" />}
          </button>
        </div>

        {result && activeTab === "result" && !executing && result.kind !== "error" && (
          <span className="pr-2 font-mono text-[11px] text-[var(--text-muted)]">
            {result.kind === "run" ? "Sample / Custom Run" : "Full Judge Submission"}
          </span>
        )}
      </div>

      {/* Console Body */}
      <div className="flex-1 overflow-y-auto p-3.5">
        {activeTab === "testcase" ? (
          <div className="space-y-3">
            {/* Case Pills */}
            <div className="flex flex-wrap items-center gap-1.5">
              {cases.map((c, idx) => {
                const active = idx === safeCaseIdx;
                return (
                  <div
                    key={c.id}
                    className={`group flex items-center rounded-lg border text-xs font-medium transition-colors ${
                      active
                        ? "border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                        : "border-transparent bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedCaseIdx(idx)}
                      className="cursor-pointer px-2.5 py-1"
                    >
                      Case {idx + 1}
                    </button>
                    {c.isCustom && (
                      <button
                        type="button"
                        onClick={() => handleRemoveCase(idx)}
                        aria-label={`Remove Case ${idx + 1}`}
                        className="mr-1 cursor-pointer rounded p-0.5 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--hard)]"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                );
              })}

              <button
                type="button"
                onClick={handleAddCase}
                aria-label="Add custom test case"
                title="Add custom test case"
                className="flex h-7 w-7 cursor-pointer items-center justify-center rounded-lg border border-dashed border-[var(--border-strong)] text-[var(--text-secondary)] transition-colors hover:border-[var(--accent)] hover:text-[var(--accent-text)]"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>

            {currentCase && (
              <div className="grid gap-3 md:grid-cols-2">
                <div>
                  <label
                    htmlFor="testcase-input"
                    className="mb-1.5 block text-[11px] font-medium uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    stdin Input
                  </label>
                  <textarea
                    id="testcase-input"
                    rows={4}
                    value={currentCase.input_data}
                    onChange={(e) => handleUpdateCase("input_data", e.target.value)}
                    spellCheck={false}
                    className="w-full resize-y rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="testcase-expected"
                    className="mb-1.5 block text-[11px] font-medium uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    Expected Output {currentCase.isCustom ? "(optional)" : ""}
                  </label>
                  <textarea
                    id="testcase-expected"
                    rows={4}
                    value={currentCase.expected_output ?? ""}
                    onChange={(e) => handleUpdateCase("expected_output", e.target.value)}
                    placeholder={
                      currentCase.isCustom ? "Leave blank to inspect stdout only" : ""
                    }
                    spellCheck={false}
                    className="w-full resize-y rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
                  />
                </div>
              </div>
            )}
          </div>
        ) : executing ? (
          <div className="flex h-full min-h-[120px] flex-col items-center justify-center gap-2 text-xs text-[var(--text-secondary)]">
            <Loader2 className="h-5 w-5 animate-spin text-[#ffa116]" />
            <span>
              {executing === "run"
                ? "Compiling & running test cases in parallel..."
                : "Compiling & judging all hidden test cases..."}
            </span>
          </div>
        ) : !result ? (
          <div className="flex h-full min-h-[120px] flex-col items-center justify-center gap-2 text-center text-xs text-[var(--text-muted)]">
            <FlaskConical className="h-5 w-5 opacity-60" />
            <p>
              Run your code (
              <kbd className="rounded border border-[var(--border-default)] px-1 py-0.5 font-mono text-[10px]">
                Ctrl+&apos;
              </kbd>
              ) or Submit (
              <kbd className="rounded border border-[var(--border-default)] px-1 py-0.5 font-mono text-[10px]">
                Ctrl+Enter
              </kbd>
              ) to inspect results here.
            </p>
          </div>
        ) : result.kind === "error" ? (
          <div className="rounded-lg border border-[var(--hard)]/40 bg-[var(--hard)]/10 p-3 text-xs text-[var(--hard)]">
            {result.message}
          </div>
        ) : result.kind === "run" ? (
          <RunResultView
            data={result.data}
            selectedIdx={selectedResultIdx}
            onSelectIdx={setSelectedResultIdx}
          />
        ) : (
          <SubmitResultView
            data={result.data}
            onAddFailedCase={onAddFailedCaseToCustom}
          />
        )}
      </div>
    </div>
  );
});

function RunResultView({
  data,
  selectedIdx,
  onSelectIdx,
}: {
  data: RunResponse;
  selectedIdx: number;
  onSelectIdx: (idx: number) => void;
}) {
  const safeIdx = Math.min(selectedIdx, Math.max(0, data.cases.length - 1));
  const activeCase = data.cases[safeIdx];

  return (
    <div className="space-y-3">
      {/* Verdict Header */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2 text-base">
          {data.status === "Accepted" ? (
            <CheckCircle2 className="h-5 w-5 text-[var(--accept)]" />
          ) : data.status === "Time Limit Exceeded" ? (
            <AlertTriangle className="h-5 w-5 text-[var(--medium)]" />
          ) : (
            <XCircle className="h-5 w-5 text-[var(--hard)]" />
          )}
          <VerdictText verdict={data.status} />
        </div>
        <span className="flex items-center gap-1 rounded bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-xs text-[var(--text-secondary)]">
          <Clock className="h-3 w-3" />
          Runtime: {data.runtime_ms} ms
        </span>
        <span className="text-xs text-[var(--text-muted)]">
          {data.passed_cases} / {data.total_cases} matched
        </span>
      </div>

      {data.compile_error && (
        <div className="rounded-lg border border-[var(--hard)]/35 bg-[var(--hard)]/10 p-3">
          <div className="mb-1 text-xs font-semibold text-[var(--hard)]">
            Compiler Error
          </div>
          <pre className="max-h-48 overflow-auto whitespace-pre-wrap font-mono text-xs text-[var(--hard)]">
            {data.compile_error}
          </pre>
        </div>
      )}

      {data.cases.length > 0 && (
        <>
          <div className="flex flex-wrap items-center gap-1.5">
            {data.cases.map((c, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => onSelectIdx(idx)}
                className={`flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                  idx === safeIdx
                    ? "border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                    : "border-transparent bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    c.passed === true
                      ? "bg-[var(--accept)]"
                      : c.passed === false
                      ? "bg-[var(--hard)]"
                      : "bg-[#3b82f6]"
                  }`}
                />
                Case {idx + 1}
              </button>
            ))}
          </div>

          {activeCase && (
            <div className="space-y-2.5">
              <div className="flex items-center gap-3 text-[11px] text-[var(--text-muted)]">
                <span>
                  Verdict: <VerdictText verdict={activeCase.status} />
                </span>
                <span className="font-mono">{activeCase.runtime_ms} ms</span>
              </div>
              <div className="grid gap-2.5 md:grid-cols-3">
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                    Input
                  </div>
                  <pre className="max-h-36 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs">
                    {activeCase.input_data || "(empty)"}
                  </pre>
                </div>
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                    Expected
                  </div>
                  <pre className="max-h-36 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--accept)]">
                    {activeCase.expected_output !== null
                      ? activeCase.expected_output || "(empty)"
                      : "(none — custom input)"}
                  </pre>
                </div>
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                    Output
                  </div>
                  <DiffOutputBlock
                    actual={activeCase.actual_output}
                    expected={activeCase.expected_output}
                    failed={activeCase.passed === false}
                  />
                </div>
              </div>

              {activeCase.stderr && (
                <div className="rounded-lg border border-[var(--hard)]/35 bg-[var(--hard)]/10 p-2.5">
                  <div className="mb-1 text-[11px] font-semibold text-[var(--hard)]">
                    stderr / Runtime Log
                  </div>
                  <pre className="max-h-36 overflow-auto whitespace-pre-wrap font-mono text-xs text-[var(--hard)]">
                    {activeCase.stderr}
                  </pre>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function SubmitResultView({
  data,
  onAddFailedCase,
}: {
  data: SubmitResponse;
  onAddFailedCase: (input: string, expected: string) => void;
}) {
  return (
    <div className="space-y-3">
      {/* Banner */}
      <div
        className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3 ${
          data.status === "Accepted"
            ? "border-[var(--accept)]/35 bg-[var(--accept)]/10"
            : data.status === "Time Limit Exceeded"
            ? "border-[var(--medium)]/35 bg-[var(--medium)]/10"
            : "border-[var(--hard)]/35 bg-[var(--hard)]/10"
        }`}
      >
        <div className="flex flex-wrap items-center gap-3">
          {data.status === "Accepted" ? (
            <CheckCircle2 className="h-5 w-5 text-[var(--accept)]" />
          ) : data.status === "Time Limit Exceeded" ? (
            <AlertTriangle className="h-5 w-5 text-[var(--medium)]" />
          ) : (
            <XCircle className="h-5 w-5 text-[var(--hard)]" />
          )}
          <span className="text-base">
            <VerdictText verdict={data.status} />
          </span>
          <span className="font-mono text-xs text-[var(--text-secondary)]">
            {data.passed_cases} / {data.total_cases} testcases passed
          </span>
          {data.newly_solved && (
            <span className="rounded-full bg-[#ffa116]/20 px-2 py-0.5 text-[11px] font-semibold text-[#ffa116]">
              First Solve!
            </span>
          )}
        </div>

        <div className="flex items-center gap-3 font-mono text-xs text-[var(--text-secondary)]">
          <span className="flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" />
            {data.runtime_ms} ms
          </span>
          {data.status === "Accepted" && (
            <span className="text-[#ffa116]">Streak: {data.current_streak}d</span>
          )}
        </div>
      </div>

      {data.error_output && (
        <div className="rounded-lg border border-[var(--hard)]/35 bg-[var(--hard)]/10 p-3">
          <div className="mb-1 text-xs font-semibold text-[var(--hard)]">
            {data.status === "Compilation Error" ? "Compiler Error" : "Error Log"}
          </div>
          <pre className="max-h-48 overflow-auto whitespace-pre-wrap font-mono text-xs text-[var(--hard)]">
            {data.error_output}
          </pre>
        </div>
      )}

      {data.failed_case && (
        <div className="space-y-2.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              Failed on Test Case #{data.failed_case.case_index + 1}
            </span>
            <button
              type="button"
              onClick={() =>
                onAddFailedCase(data.failed_case!.input, data.failed_case!.expected)
              }
              className="cursor-pointer rounded border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2 py-1 text-[11px] font-medium text-[var(--text-primary)] hover:border-[var(--accent)]"
            >
              + Add to Testcases
            </button>
          </div>

          <div className="grid gap-2.5 md:grid-cols-3">
            <div>
              <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                Input
              </div>
              <pre className="max-h-36 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs">
                {data.failed_case.input || "(empty)"}
              </pre>
            </div>
            <div>
              <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                Expected Output
              </div>
              <pre className="max-h-36 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--accept)]">
                {data.failed_case.expected || "(empty)"}
              </pre>
            </div>
            <div>
              <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                Actual Output
              </div>
              <DiffOutputBlock
                actual={data.failed_case.actual}
                expected={data.failed_case.expected}
                failed={true}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

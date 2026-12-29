import { useState } from "react";
import { Check, Clock, Copy, FileCode2, X } from "lucide-react";
import { LANGUAGE_META } from "../lib/api";
import type { Submission } from "../types/api";
import { VerdictText } from "./Badges";

export function SubmissionModal({
  submission,
  onClose,
  onLoadIntoEditor,
}: {
  submission: Submission | null;
  onClose: () => void;
  onLoadIntoEditor?: (sub: Submission) => void;
}) {
  const [copied, setCopied] = useState(false);

  if (!submission) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(submission.code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="submission-modal-title"
      onClick={onClose}
    >
      <div
        className="flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-2 border-b border-[var(--border-default)] px-4 py-3 sm:px-5 sm:py-3.5">
          <div className="flex flex-wrap items-center gap-2 sm:gap-3">
            <h2 id="submission-modal-title" className="text-sm">
              <VerdictText verdict={submission.status} />
            </h2>
            <span className="rounded bg-[var(--bg-surface-elevated)] px-2 py-0.5 font-mono text-xs text-[var(--text-primary)]">
              {LANGUAGE_META[submission.language].label}
            </span>
            <span className="text-xs text-[var(--text-secondary)]">
              {submission.passed_cases} / {submission.total_cases} passed
            </span>
            {submission.runtime_ms !== null && (
              <span className="flex items-center gap-1 text-xs text-[var(--text-muted)]">
                <Clock className="h-3.5 w-3.5" />
                {submission.runtime_ms} ms
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close submission detail"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-5">
          <div className="text-xs text-[var(--text-muted)]">
            Submitted at <span className="font-mono">{submission.submitted_at}</span>
          </div>

          {submission.error_output && (
            <div className="rounded-lg border border-[var(--hard)]/35 bg-[var(--hard)]/10 p-3">
              <div className="mb-1.5 text-xs font-semibold text-[var(--hard)]">
                Error Output
              </div>
              <pre className="max-h-48 overflow-auto whitespace-pre-wrap font-mono text-xs text-[var(--hard)]">
                {submission.error_output}
              </pre>
            </div>
          )}

          {submission.failed_case && (
            <div className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-3.5">
              <div className="mb-2 text-xs font-semibold text-[var(--text-secondary)]">
                First Failing Test Case (#{submission.failed_case.case_index + 1})
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                    Input
                  </div>
                  <pre className="max-h-32 overflow-auto rounded bg-[var(--bg-code)] p-2 font-mono text-xs">
                    {submission.failed_case.input || "(empty)"}
                  </pre>
                </div>
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                    Expected
                  </div>
                  <pre className="max-h-32 overflow-auto rounded bg-[var(--bg-code)] p-2 font-mono text-xs text-[var(--accept)]">
                    {submission.failed_case.expected || "(empty)"}
                  </pre>
                </div>
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[var(--text-muted)]">
                    Actual
                  </div>
                  <pre className="max-h-32 overflow-auto rounded bg-[var(--bg-code)] p-2 font-mono text-xs text-[var(--hard)]">
                    {submission.failed_case.actual || "(empty)"}
                  </pre>
                </div>
              </div>
            </div>
          )}

          <div>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--text-secondary)]">
                Submitted Source Code
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleCopy}
                  className="flex cursor-pointer items-center gap-1.5 rounded-md border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-[var(--accept)]" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      Copy
                    </>
                  )}
                </button>
                {onLoadIntoEditor && (
                  <button
                    type="button"
                    onClick={() => {
                      onLoadIntoEditor(submission);
                      onClose();
                    }}
                    className="flex cursor-pointer items-center gap-1.5 rounded-md bg-[#ffa116] px-2.5 py-1 text-xs font-semibold text-[#1a1a1a] hover:opacity-90"
                  >
                    <FileCode2 className="h-3.5 w-3.5" />
                    Load into Editor
                  </button>
                )}
              </div>
            </div>
            <pre className="max-h-[42vh] overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-3.5 font-mono text-xs leading-relaxed text-[var(--text-primary)]">
              {submission.code}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}

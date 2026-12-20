import { memo, useEffect, useState } from "react";
import {
  FileText,
  Folder,
  GitBranch,
  GitCommitHorizontal,
  Link as LinkIcon,
  Tag,
} from "lucide-react";
import type { GitSnapshot, WorkspaceFileEntry } from "../types/api";

interface WorkspaceInspectorProps {
  files: WorkspaceFileEntry[];
  git?: GitSnapshot | null;
  title?: string;
  compact?: boolean;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

export const WorkspaceInspector = memo(function WorkspaceInspector({
  files,
  git,
  title,
  compact = false,
}: WorkspaceInspectorProps) {
  const firstPreviewable = files.find((f) => f.preview !== undefined)?.path ?? null;
  const [selectedPath, setSelectedPath] = useState<string | null>(firstPreviewable);

  useEffect(() => {
    setSelectedPath((prev) => {
      if (prev && files.some((f) => f.path === prev)) return prev;
      return files.find((f) => f.preview !== undefined)?.path ?? null;
    });
  }, [files]);

  const selectedFile = files.find((f) => f.path === selectedPath) ?? null;

  return (
    <div className="space-y-3.5">
      {title && (
        <div className="text-xs font-semibold text-[var(--text-primary)]">{title}</div>
      )}

      {/* Git Repository State Card (for Git track) */}
      {git && (
        <div className="overflow-hidden rounded-xl border border-[#f97316]/30 bg-[var(--bg-subtle)]">
          <div className="flex items-center justify-between border-b border-[var(--border-default)] bg-[#f97316]/10 px-3 py-2">
            <span className="flex items-center gap-1.5 text-xs font-semibold text-[#f97316]">
              <GitBranch className="h-3.5 w-3.5" />
              Repository State
            </span>
            <span className="rounded bg-[var(--bg-surface)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-secondary)]">
              {git.initialized ? ".git initialized" : "uninitialized"}
            </span>
          </div>

          <div className="space-y-2.5 p-3">
            {git.graph && (
              <div>
                <div className="mb-1 flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  <GitCommitHorizontal className="h-3 w-3" />
                  Commit Graph
                </div>
                <pre className="max-h-40 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-[11px] leading-relaxed text-[var(--text-primary)]">
                  {git.graph}
                </pre>
              </div>
            )}

            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  git status
                </div>
                <pre className="max-h-28 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2 font-mono text-[11px] text-[var(--text-secondary)]">
                  {git.status || "(clean)"}
                </pre>
              </div>
              <div>
                <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Branches &amp; Refs
                </div>
                <pre className="max-h-28 overflow-auto rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2 font-mono text-[11px] text-[var(--text-secondary)]">
                  {git.branches || "(no branches yet)"}
                  {git.tags ? `\n\nTags:\n${git.tags}` : ""}
                  {git.stashes ? `\n\nStashes:\n${git.stashes}` : ""}
                </pre>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Workspace File Tree + Clickable Preview */}
      <div className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)]">
        <div className="flex items-center justify-between border-b border-[var(--border-default)] px-3 py-2">
          <span className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
            <Folder className="h-3.5 w-3.5 text-[#22c55e]" />
            Workspace Files
          </span>
          <span className="font-mono text-[10px] text-[var(--text-muted)]">
            {files.length} {files.length === 1 ? "entry" : "entries"}
          </span>
        </div>

        {files.length === 0 ? (
          <div className="px-3 py-5 text-center text-xs text-[var(--text-muted)]">
            Empty working directory.
          </div>
        ) : (
          <div className={compact ? "space-y-2 p-2.5" : "grid gap-2.5 p-2.5 md:grid-cols-2"}>
            <div className="max-h-56 space-y-1 overflow-y-auto pr-1">
              {files.map((entry) => {
                const selected = entry.path === selectedPath;
                const clickable = entry.preview !== undefined;
                return (
                  <button
                    key={entry.path}
                    type="button"
                    disabled={!clickable}
                    onClick={() => clickable && setSelectedPath(entry.path)}
                    className={`flex w-full items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-left text-xs transition-colors ${
                      selected
                        ? "border-[#22c55e]/50 bg-[#22c55e]/12 text-[var(--text-primary)]"
                        : clickable
                        ? "cursor-pointer border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:bg-[var(--bg-surface-hover)]"
                        : "border-transparent bg-transparent text-[var(--text-secondary)]"
                    }`}
                  >
                    <div className="flex min-w-0 items-center gap-1.5 font-mono text-[11px]">
                      {entry.type === "dir" ? (
                        <Folder className="h-3.5 w-3.5 shrink-0 text-[#ffa116]" />
                      ) : entry.type === "symlink" ? (
                        <LinkIcon className="h-3.5 w-3.5 shrink-0 text-[#38bdf8]" />
                      ) : (
                        <FileText className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
                      )}
                      <span className="truncate">
                        {entry.path}
                        {entry.type === "dir" ? "/" : ""}
                      </span>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5 font-mono text-[10px] text-[var(--text-muted)]">
                      <span>{entry.mode}</span>
                      {entry.type === "file" && <span>{formatSize(entry.size)}</span>}
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-col overflow-hidden rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)]">
              <div className="flex items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-surface)] px-2.5 py-1.5">
                <span className="truncate font-mono text-[11px] font-semibold text-[var(--text-primary)]">
                  {selectedFile ? selectedFile.path : "Select a file to preview"}
                </span>
                {selectedFile && (
                  <span className="inline-flex items-center gap-1 font-mono text-[10px] text-[var(--text-muted)]">
                    <Tag className="h-2.5 w-2.5" />
                    {selectedFile.mode}
                  </span>
                )}
              </div>
              <pre className="max-h-48 flex-1 overflow-auto p-2.5 font-mono text-[11px] leading-relaxed text-[var(--text-primary)]">
                {selectedFile?.preview !== undefined
                  ? selectedFile.preview || "(empty file)"
                  : "Click any text file on the left to inspect its contents."}
              </pre>
            </div>
          </div>
        )}
      </div>
    </div>
  );
});

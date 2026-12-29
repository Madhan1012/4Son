import type { RefObject } from "react";
import type { editor as MonacoEditor } from "monaco-editor";
import {
  CloudUpload,
  IndentDecrease,
  IndentIncrease,
  Loader2,
  Play,
} from "lucide-react";

type ToolbarMode = "code" | "sql" | "shell";

const SYMBOLS_BY_MODE: Record<ToolbarMode, string[]> = {
  code: ["(", ")", "{", "}", "[", "]", "<", ">", ";", ":", '"', "'", "=", "_", "-", "!", "&", "|", "->", "=>"],
  sql: ["(", ")", "'", '"', ",", ";", "*", "=", "<>", "_", "%", "[", "]", "-", "+"],
  shell: ["(", ")", "{", "}", "[", "]", "|", "$", '"', "'", "`", "/", "-", ">", "<", "&", ";", "=", "_"],
};

const WRAP_PAIRS: Record<string, string> = {
  "(": ")",
  "{": "}",
  "[": "]",
  '"': '"',
  "'": "'",
  "`": "`",
};

interface MobileCodeToolbarProps {
  editorRef: RefObject<MonacoEditor.IStandaloneCodeEditor | null>;
  mode?: ToolbarMode;
  tabSize?: number;
  onRun: () => void;
  onSubmit: () => void;
  executing: "run" | "submit" | null;
  disabled?: boolean;
  accentColor?: string;
  submitLabel?: string;
}

export function MobileCodeToolbar({
  editorRef,
  mode = "code",
  tabSize = 4,
  onRun,
  onSubmit,
  executing,
  disabled = false,
  accentColor = "#ffa116",
  submitLabel = "Submit",
}: MobileCodeToolbarProps) {
  const symbols = SYMBOLS_BY_MODE[mode];

  const insertSymbol = (sym: string) => {
    const ed = editorRef.current;
    if (!ed) return;
    const selection = ed.getSelection();
    if (!selection) {
      ed.focus();
      return;
    }

    const model = ed.getModel();
    const pairEnd = WRAP_PAIRS[sym];
    if (model && pairEnd && !selection.isEmpty()) {
      const selectedText = model.getValueInRange(selection);
      ed.executeEdits("mobile-toolbar", [
        {
          range: selection,
          text: `${sym}${selectedText}${pairEnd}`,
          forceMoveMarkers: true,
        },
      ]);
    } else {
      ed.executeEdits("mobile-toolbar", [
        {
          range: selection,
          text: sym,
          forceMoveMarkers: true,
        },
      ]);
    }
    ed.focus();
  };

  const handleIndent = () => {
    const ed = editorRef.current;
    if (!ed) return;
    const selection = ed.getSelection();
    if (selection && !selection.isEmpty()) {
      ed.trigger("mobile-toolbar", "editor.action.indentLines", null);
    } else if (selection) {
      ed.executeEdits("mobile-toolbar", [
        {
          range: selection,
          text: " ".repeat(tabSize),
          forceMoveMarkers: true,
        },
      ]);
    }
    ed.focus();
  };

  const handleOutdent = () => {
    const ed = editorRef.current;
    if (!ed) return;
    ed.trigger("mobile-toolbar", "editor.action.outdentLines", null);
    ed.focus();
  };

  return (
    <div
      className="pb-safe shrink-0 border-t border-[var(--border-default)] bg-[var(--bg-subtle)]"
      role="toolbar"
      aria-label="Mobile code editing toolbar"
    >
      {/* Row 1: Indent / Outdent + Horizontally Scrollable Brackets & Symbols */}
      <div className="no-scrollbar flex items-center gap-1 overflow-x-auto px-2 py-1.5">
        <button
          type="button"
          onMouseDown={(e) => e.preventDefault()}
          onClick={handleIndent}
          aria-label="Indent"
          title="Indent"
          className="flex h-8 shrink-0 cursor-pointer items-center gap-1 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2 font-mono text-[11px] font-semibold text-[var(--text-primary)] active:bg-[var(--bg-surface-hover)]"
        >
          <IndentIncrease className="h-3.5 w-3.5" />
          <span>Tab</span>
        </button>

        <button
          type="button"
          onMouseDown={(e) => e.preventDefault()}
          onClick={handleOutdent}
          aria-label="Outdent"
          title="Outdent"
          className="flex h-8 shrink-0 cursor-pointer items-center justify-center rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2 text-[var(--text-secondary)] active:bg-[var(--bg-surface-hover)]"
        >
          <IndentDecrease className="h-3.5 w-3.5" />
        </button>

        <div className="mx-0.5 h-5 w-px shrink-0 bg-[var(--border-default)]" />

        {symbols.map((sym) => (
          <button
            key={sym}
            type="button"
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => insertSymbol(sym)}
            aria-label={`Insert ${sym}`}
            className="flex h-8 min-w-[34px] shrink-0 cursor-pointer items-center justify-center rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-2 font-mono text-xs font-semibold text-[var(--text-primary)] active:border-[var(--accent)] active:bg-[var(--bg-surface-hover)]"
          >
            {sym}
          </button>
        ))}
      </div>

      {/* Row 2: Touch-Friendly Run & Submit Actions */}
      <div className="grid grid-cols-2 gap-2 border-t border-[var(--border-default)]/70 px-2 pt-1.5">
        <button
          type="button"
          onClick={onRun}
          disabled={executing !== null || disabled}
          className="flex h-9 cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs font-semibold text-[var(--text-primary)] active:bg-[var(--bg-surface-hover)] disabled:cursor-not-allowed disabled:opacity-50"
        >
          {executing === "run" ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" style={{ color: accentColor }} />
          ) : (
            <Play className="h-3.5 w-3.5 fill-current text-[var(--text-secondary)]" />
          )}
          <span>Run</span>
        </button>

        <button
          type="button"
          onClick={onSubmit}
          disabled={executing !== null || disabled}
          className="flex h-9 cursor-pointer items-center justify-center gap-1.5 rounded-lg bg-[#2cbb5d] text-xs font-semibold text-[#0d1f13] active:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {executing === "submit" ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <CloudUpload className="h-3.5 w-3.5" />
          )}
          <span>{submitLabel}</span>
        </button>
      </div>
    </div>
  );
}

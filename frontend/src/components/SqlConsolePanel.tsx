import { memo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Code,
  Database,
  FlaskConical,
  Loader2,
  Plus,
  Table2,
  Terminal,
  X,
  XCircle,
} from "lucide-react";
import type {
  SqlCaseResult,
  SqlRunResponse,
  SqlSubmitResponse,
  SqlTableSnapshot,
} from "../types/api";
import { VerdictText } from "./Badges";

export interface EditableSqlCase {
  id: string;
  case_name: string;
  seed_sql: string;
  input_tables: SqlTableSnapshot[];
  expected_columns: string[] | null;
  expected_rows: (string | number | null)[][] | null;
  isCustom: boolean;
}

export type SqlConsoleResult =
  | { kind: "run"; data: SqlRunResponse }
  | { kind: "submit"; data: SqlSubmitResponse }
  | { kind: "error"; message: string }
  | null;

interface SqlConsolePanelProps {
  activeTab: "testcase" | "result";
  onTabChange: (tab: "testcase" | "result") => void;
  cases: EditableSqlCase[];
  onCasesChange: (cases: EditableSqlCase[]) => void;
  result: SqlConsoleResult;
  executing: "run" | "submit" | null;
  orderSensitive: boolean;
  onAddFailedCaseToCustom: (fc: SqlCaseResult) => void;
}

function renderCell(val: string | number | null | undefined) {
  if (val === null || val === undefined) {
    return (
      <span className="rounded bg-[var(--bg-surface-elevated)] px-1 py-0.5 font-mono text-[10px] italic text-[var(--text-muted)]">
        NULL
      </span>
    );
  }
  return String(val);
}

function rowSignature(row: (string | number | null)[]): string {
  return JSON.stringify(row.map((v) => (v === null ? null : String(v))));
}

export function DataTableView({
  title,
  columns,
  rows,
  emptyLabel = "(0 rows)",
  highlightRowMismatch,
  accentClass = "",
}: {
  title?: string;
  columns: string[];
  rows: (string | number | null)[][];
  emptyLabel?: string;
  highlightRowMismatch?: (row: (string | number | null)[], idx: number) => boolean;
  accentClass?: string;
}) {
  return (
    <div className="overflow-hidden rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)]">
      {title && (
        <div className="flex items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1.5 text-[11px] font-semibold">
          <span className={accentClass || "text-[var(--text-secondary)]"}>{title}</span>
          <span className="font-mono text-[10px] font-normal text-[var(--text-muted)]">
            {rows.length} {rows.length === 1 ? "row" : "rows"}
          </span>
        </div>
      )}
      {columns.length === 0 ? (
        <div className="px-3 py-2.5 font-mono text-xs text-[var(--text-muted)]">
          {emptyLabel}
        </div>
      ) : (
        <div className="max-h-44 overflow-auto">
          <table className="w-full border-collapse text-left font-mono text-[11px]">
            <thead>
              <tr className="border-b border-[var(--border-default)] bg-[var(--bg-subtle)]/70 text-[var(--text-secondary)]">
                {columns.map((col, ci) => (
                  <th
                    key={`${col}-${ci}`}
                    className="whitespace-nowrap px-2.5 py-1.5 font-semibold"
                  >
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-default)]/70">
              {rows.length === 0 ? (
                <tr>
                  <td
                    colSpan={columns.length}
                    className="px-2.5 py-2 text-center text-[var(--text-muted)]"
                  >
                    {emptyLabel}
                  </td>
                </tr>
              ) : (
                rows.map((row, ri) => {
                  const bad = highlightRowMismatch ? highlightRowMismatch(row, ri) : false;
                  return (
                    <tr
                      key={ri}
                      className={
                        bad
                          ? "bg-[var(--hard)]/14 text-[var(--hard)]"
                          : "text-[var(--text-primary)]"
                      }
                    >
                      {row.map((cell, ci) => (
                        <td key={ci} className="whitespace-nowrap px-2.5 py-1.5">
                          {renderCell(cell)}
                        </td>
                      ))}
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export const SqlConsolePanel = memo(function SqlConsolePanel({
  activeTab,
  onTabChange,
  cases,
  onCasesChange,
  result,
  executing,
  orderSensitive,
  onAddFailedCaseToCustom,
}: SqlConsolePanelProps) {
  const [selectedCaseIdx, setSelectedCaseIdx] = useState(0);
  const [selectedResultIdx, setSelectedResultIdx] = useState(0);
  const [showRawSeedSql, setShowRawSeedSql] = useState(false);

  const safeCaseIdx = Math.min(selectedCaseIdx, Math.max(0, cases.length - 1));
  const currentCase = cases[safeCaseIdx];

  const handleAddCase = () => {
    const templateSeed = cases[0]?.seed_sql ?? "";
    const nextIdx = cases.length + 1;
    const nextCases: EditableSqlCase[] = [
      ...cases,
      {
        id: `custom-sql-${Date.now()}`,
        case_name: `Custom ${nextIdx}`,
        seed_sql: templateSeed,
        input_tables: [],
        expected_columns: null,
        expected_rows: null,
        isCustom: true,
      },
    ];
    onCasesChange(nextCases);
    setSelectedCaseIdx(nextCases.length - 1);
    setShowRawSeedSql(true);
  };

  const handleRemoveCase = (idx: number) => {
    if (cases.length <= 1) return;
    const next = cases.filter((_, i) => i !== idx);
    onCasesChange(next);
    setSelectedCaseIdx(Math.max(0, Math.min(safeCaseIdx, next.length - 1)));
  };

  const handleUpdateSeedSql = (nextSeed: string) => {
    onCasesChange(
      cases.map((c, idx) =>
        idx === safeCaseIdx
          ? { ...c, seed_sql: nextSeed, expected_columns: c.isCustom ? null : c.expected_columns, expected_rows: c.isCustom ? null : c.expected_rows }
          : c
      )
    );
  };

  return (
    <div className="flex h-full flex-col bg-[var(--bg-surface)]">
      {/* Console Tab Bar */}
      <div className="flex h-9 shrink-0 items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-subtle)] px-2">
        <div className="flex items-center gap-1" role="tablist" aria-label="SQL console tabs">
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
            <Table2 className="h-3.5 w-3.5 text-[#38bdf8]" />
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
            {executing && <Loader2 className="h-3 w-3 animate-spin text-[#38bdf8]" />}
          </button>
        </div>

        <span className="pr-2 font-mono text-[10px] text-[var(--text-muted)]">
          {orderSensitive ? "Row order matters" : "Row order ignored"}
        </span>
      </div>

      {/* Console Body */}
      <div className="flex-1 overflow-y-auto p-3.5">
        {activeTab === "testcase" ? (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {cases.map((c, idx) => {
                  const active = idx === safeCaseIdx;
                  return (
                    <div
                      key={c.id}
                      className={`flex items-center rounded-lg border text-xs font-medium transition-colors ${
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
                        {c.case_name && !c.case_name.startsWith("Case ") && (
                          <span className="ml-1 hidden text-[10px] text-[var(--text-muted)] sm:inline">
                            · {c.case_name}
                          </span>
                        )}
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
                  aria-label="Add custom SQL test case"
                  title="Add custom SQL test case"
                  className="flex h-7 w-7 cursor-pointer items-center justify-center rounded-lg border border-dashed border-[var(--border-strong)] text-[var(--text-secondary)] transition-colors hover:border-[#38bdf8] hover:text-[#38bdf8]"
                >
                  <Plus className="h-3.5 w-3.5" />
                </button>
              </div>

              <button
                type="button"
                onClick={() => setShowRawSeedSql((v) => !v)}
                className="flex cursor-pointer items-center gap-1 rounded-md border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2 py-1 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                <Code className="h-3 w-3" />
                <span>{showRawSeedSql ? "Show Input Tables" : "Edit Seed SQL"}</span>
              </button>
            </div>

            {currentCase && (
              <>
                {showRawSeedSql || currentCase.input_tables.length === 0 ? (
                  <div>
                    <label
                      htmlFor="sql-seed-editor"
                      className="mb-1.5 block text-[11px] font-medium uppercase tracking-wide text-[var(--text-muted)]"
                    >
                      Case Seed SQL (INSERT statements)
                    </label>
                    <textarea
                      id="sql-seed-editor"
                      rows={5}
                      value={currentCase.seed_sql}
                      onChange={(e) => handleUpdateSeedSql(e.target.value)}
                      spellCheck={false}
                      className="w-full resize-y rounded-lg border border-[var(--border-default)] bg-[var(--bg-code)] p-2.5 font-mono text-xs text-[var(--text-primary)] focus:border-[#38bdf8] focus:outline-none"
                    />
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="grid gap-3 md:grid-cols-2">
                      {currentCase.input_tables.map((tbl) => (
                        <DataTableView
                          key={tbl.table}
                          title={`Input: ${tbl.table}`}
                          columns={tbl.columns}
                          rows={tbl.rows}
                        />
                      ))}
                    </div>

                    {currentCase.expected_columns && currentCase.expected_rows && (
                      <DataTableView
                        title="Expected Output"
                        accentClass="text-[var(--accept)]"
                        columns={currentCase.expected_columns}
                        rows={currentCase.expected_rows}
                      />
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        ) : executing ? (
          <div className="flex h-full min-h-[120px] flex-col items-center justify-center gap-2 text-xs text-[var(--text-secondary)]">
            <Loader2 className="h-5 w-5 animate-spin text-[#38bdf8]" />
            <span>
              {executing === "run"
                ? "Executing query in isolated in-memory SQLite..."
                : "Judging query across all SQL test cases..."}
            </span>
          </div>
        ) : !result ? (
          <div className="flex h-full min-h-[120px] flex-col items-center justify-center gap-2 text-center text-xs text-[var(--text-muted)]">
            <FlaskConical className="h-5 w-5 opacity-60" />
            <p>
              Run your SQL query (
              <kbd className="rounded border border-[var(--border-default)] px-1 py-0.5 font-mono text-[10px]">
                Ctrl+&apos;
              </kbd>
              ) or Submit (
              <kbd className="rounded border border-[var(--border-default)] px-1 py-0.5 font-mono text-[10px]">
                Ctrl+Enter
              </kbd>
              ) to inspect result tables here.
            </p>
          </div>
        ) : result.kind === "error" ? (
          <div className="rounded-lg border border-[var(--hard)]/40 bg-[var(--hard)]/10 p-3 text-xs text-[var(--hard)]">
            {result.message}
          </div>
        ) : result.kind === "run" ? (
          <SqlRunResultView
            data={result.data}
            selectedIdx={selectedResultIdx}
            onSelectIdx={setSelectedResultIdx}
            orderSensitive={orderSensitive}
          />
        ) : (
          <SqlSubmitResultView
            data={result.data}
            orderSensitive={orderSensitive}
            onAddFailedCase={onAddFailedCaseToCustom}
          />
        )}
      </div>
    </div>
  );
});

function CaseComparisonTables({
  item,
  orderSensitive,
}: {
  item: SqlCaseResult;
  orderSensitive: boolean;
}) {
  const expectedSet =
    item.expected_rows && !orderSensitive
      ? new Set(item.expected_rows.map(rowSignature))
      : null;

  const isRowBad = (row: (string | number | null)[], idx: number): boolean => {
    if (item.passed !== false || !item.expected_rows) return false;
    if (orderSensitive) {
      const exp = item.expected_rows[idx];
      return !exp || rowSignature(exp) !== rowSignature(row);
    }
    return expectedSet ? !expectedSet.has(rowSignature(row)) : false;
  };

  return (
    <div className="space-y-3">
      {item.error && (
        <div className="rounded-lg border border-[var(--hard)]/35 bg-[var(--hard)]/10 p-3">
          <div className="mb-1 text-xs font-semibold text-[var(--hard)]">
            SQLite Error
          </div>
          <pre className="max-h-40 overflow-auto whitespace-pre-wrap font-mono text-xs text-[var(--hard)]">
            {item.error}
          </pre>
        </div>
      )}

      {!item.error && (
        <div
          className={`grid gap-3 ${
            item.expected_columns ? "lg:grid-cols-2" : "grid-cols-1"
          }`}
        >
          {item.expected_columns && item.expected_rows && (
            <DataTableView
              title="Expected Output"
              accentClass="text-[var(--accept)]"
              columns={item.expected_columns}
              rows={item.expected_rows}
            />
          )}
          <DataTableView
            title="Your Output"
            accentClass={
              item.passed === false
                ? "text-[var(--hard)]"
                : item.passed === true
                ? "text-[var(--accept)]"
                : "text-[#38bdf8]"
            }
            columns={item.actual_columns}
            rows={item.actual_rows}
            highlightRowMismatch={isRowBad}
          />
        </div>
      )}

      {item.input_tables.length > 0 && (
        <details className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)]">
          <summary className="flex cursor-pointer items-center gap-1.5 px-3 py-2 text-[11px] font-medium text-[var(--text-secondary)]">
            <Database className="h-3 w-3 text-[#38bdf8]" />
            Inspect Input Tables ({item.input_tables.length})
          </summary>
          <div className="grid gap-2.5 border-t border-[var(--border-default)] p-2.5 md:grid-cols-2">
            {item.input_tables.map((t) => (
              <DataTableView
                key={t.table}
                title={t.table}
                columns={t.columns}
                rows={t.rows}
              />
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

function SqlRunResultView({
  data,
  selectedIdx,
  onSelectIdx,
  orderSensitive,
}: {
  data: SqlRunResponse;
  selectedIdx: number;
  onSelectIdx: (idx: number) => void;
  orderSensitive: boolean;
}) {
  const safeIdx = Math.min(selectedIdx, Math.max(0, data.cases.length - 1));
  const activeCase = data.cases[safeIdx];

  return (
    <div className="space-y-3">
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
          {data.runtime_ms} ms
        </span>
        <span className="text-xs text-[var(--text-muted)]">
          {data.passed_cases} / {data.total_cases} matched
        </span>
      </div>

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
                      : "bg-[#38bdf8]"
                  }`}
                />
                Case {idx + 1}
              </button>
            ))}
          </div>

          {activeCase && (
            <CaseComparisonTables item={activeCase} orderSensitive={orderSensitive} />
          )}
        </>
      )}
    </div>
  );
}

function SqlSubmitResultView({
  data,
  orderSensitive,
  onAddFailedCase,
}: {
  data: SqlSubmitResponse;
  orderSensitive: boolean;
  onAddFailedCase: (fc: SqlCaseResult) => void;
}) {
  return (
    <div className="space-y-3">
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
            {data.passed_cases} / {data.total_cases} cases passed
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

      {data.failed_case && (
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              Failed on Test Case #{data.failed_case.case_index + 1} (
              {data.failed_case.case_name})
            </span>
            <button
              type="button"
              onClick={() => onAddFailedCase(data.failed_case!)}
              className="cursor-pointer rounded border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2 py-1 text-[11px] font-medium text-[var(--text-primary)] hover:border-[#38bdf8]"
            >
              + Add to Testcases
            </button>
          </div>
          <CaseComparisonTables
            item={data.failed_case}
            orderSensitive={orderSensitive}
          />
        </div>
      )}
    </div>
  );
}

export type Language = "python" | "c" | "rust" | "java";
export type Difficulty = "Easy" | "Medium" | "Hard";
export type SourcePlatform = "LeetCode" | "HackerRank" | "CodeChef";
export type SqlSourcePlatform = "LeetCode" | "HackerRank" | "CodeChef" | "StrataScratch" | "Custom";
export type ProblemStatus = "Solved" | "Attempted" | "Todo";
export type Verdict =
  | "Accepted"
  | "Wrong Answer"
  | "Time Limit Exceeded"
  | "Compilation Error"
  | "Runtime Error";
export type SqlVerdict =
  | "Accepted"
  | "Wrong Answer"
  | "Time Limit Exceeded"
  | "Runtime Error";

export interface Profile {
  id: number;
  username: string;
  display_name: string;
  avatar_color: string;
  preferred_lang: Language;
  current_streak: number;
  longest_streak: number;
  last_solved_date: string | null;
  created_at: string;
}

export interface ToolchainInfo {
  language: Language;
  label: string;
  command: string;
  available: boolean;
  version: string | null;
}

export interface SqliteEngineInfo {
  engine: string;
  label: string;
  available: boolean;
  version: string;
}

export interface ToolchainsResponse {
  toolchains: Record<Language, ToolchainInfo>;
  supported_languages: Language[];
  sqlite?: SqliteEngineInfo;
}

export interface TopicCount {
  name: string;
  count: number;
  solved: number;
}

export interface ProblemSummary {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: SourcePlatform;
  source_url: string | null;
  topics: string[];
  status: ProblemStatus;
  solved_languages: Language[];
  is_bookmarked: boolean;
}

export interface ProblemListResponse {
  problems: ProblemSummary[];
  total_count: number;
  counts: Record<string, number>;
  solved_counts: Record<string, number>;
  targets: {
    Easy: number;
    Medium: number;
    Hard: number;
    Total: number;
  };
  topics: TopicCount[];
}

export interface ExampleItem {
  input: string;
  output: string;
  explanation?: string | null;
}

export interface ProblemTemplate {
  language: Language;
  starter_code: string;
  has_driver: boolean;
}

export interface TestCase {
  id: number;
  input_data: string;
  expected_output: string;
  is_sample: boolean;
  order_index: number;
}

export interface ProblemDetail {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: SourcePlatform;
  source_url: string | null;
  description_md: string;
  constraints_md: string;
  examples: ExampleItem[];
  hints: string[];
  io_mode: "stdio" | "driver";
  time_limit_ms: number;
  memory_limit_mb: number;
  topics: string[];
  templates: Partial<Record<Language, ProblemTemplate>>;
  sample_cases: TestCase[];
  drafts: Partial<Record<Language, string>>;
  notes_md: string;
  is_bookmarked: boolean;
  status: ProblemStatus;
  solved_languages: Language[];
  total_test_cases: number;
  prev_slug: string | null;
  next_slug: string | null;
}

export interface CaseResult {
  case_index: number;
  status: Verdict;
  runtime_ms: number;
  input_data: string;
  expected_output: string | null;
  actual_output: string;
  stderr: string;
  passed: boolean | null;
  is_custom: boolean;
}

export interface RunResponse {
  status: Verdict;
  runtime_ms: number;
  passed_cases: number;
  total_cases: number;
  compile_error: string | NoneOrString;
  cases: CaseResult[];
}

type NoneOrString = string | null;

export interface FailedCaseDetail {
  case_index: number;
  input: string;
  expected: string;
  actual: string;
  stdout: string;
  stderr?: string;
}

export interface SubmitResponse {
  submission_id: number;
  status: Verdict;
  runtime_ms: number;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  failed_case: FailedCaseDetail | null;
  submitted_at: string;
  current_streak: number;
  longest_streak: number;
  newly_solved: boolean;
}

export interface Submission {
  id: number;
  profile_id: number;
  problem_id: number;
  problem_number: number | null;
  problem_slug: string | null;
  problem_title: string | null;
  problem_difficulty: Difficulty | null;
  language: Language;
  code: string;
  status: Verdict;
  runtime_ms: number | null;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  failed_case: FailedCaseDetail | null;
  submitted_at: string;
}

export interface HeatmapDay {
  date: string;
  submissions_count: number;
  accepted_count: number;
  unique_solved_count: number;
  level: 0 | 1 | 2 | 3 | 4;
}

export interface ProfileStats {
  profile: Profile;
  difficulty: {
    Easy: { solved: number; available: number; target: number };
    Medium: { solved: number; available: number; target: number };
    Hard: { solved: number; available: number; target: number };
    total_solved: number;
    total_available: number;
    total_target: number;
  };
  languages: Record<Language, number>;
  topics: { name: string; solved: number; total: number }[];
  sql?: {
    difficulty: {
      Easy: { solved: number; available: number };
      Medium: { solved: number; available: number };
      Hard: { solved: number; available: number };
    };
    total_solved: number;
    total_available: number;
    total_target: number;
    topics: { name: string; solved: number; total: number }[];
    total_submissions: number;
    total_accepted: number;
  };
  activity: {
    current_streak: number;
    longest_streak: number;
    total_active_days: number;
    total_submissions: number;
    total_accepted: number;
    solved_today: boolean;
    window_submissions: number;
    window_active_days: number;
  };
  available_years: number[];
  selected_year: number | null;
  heatmap: HeatmapDay[];
}

// ---------------------------------------------------------------------------
// Dedicated SQL Practice Section Types
// ---------------------------------------------------------------------------

export interface SqlColumnMeta {
  name: string;
  type: string;
  pk?: boolean;
}

export interface SqlTableSchema {
  table: string;
  columns: SqlColumnMeta[];
}

export interface SqlTableSnapshot {
  table: string;
  columns: string[];
  rows: (string | number | null)[][];
  truncated?: boolean;
}

export interface SqlProblemSummary {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: SqlSourcePlatform;
  source_url: string | null;
  topics: string[];
  status: ProblemStatus;
  is_bookmarked: boolean;
  order_sensitive: boolean;
  query_mode: "select" | "dml";
}

export interface SqlProblemListResponse {
  problems: SqlProblemSummary[];
  total_count: number;
  counts: Record<string, number>;
  solved_counts: Record<string, number>;
  total_target: number;
  topics: TopicCount[];
}

export interface SqlSampleCase {
  id: number;
  case_name: string;
  seed_sql: string;
  input_tables: SqlTableSnapshot[];
  expected_columns: string[];
  expected_rows: (string | number | null)[][];
  is_sample: boolean;
  order_index: number;
}

export interface SqlProblemDetail {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: SqlSourcePlatform;
  source_url: string | null;
  description_md: string;
  schema_sql: string;
  schema_meta: SqlTableSchema[];
  examples: ExampleItem[];
  hints: string[];
  starter_sql: string;
  order_sensitive: boolean;
  query_mode: "select" | "dml";
  time_limit_ms: number;
  topics: string[];
  sample_cases: SqlSampleCase[];
  draft_sql: string | null;
  notes_md: string;
  is_bookmarked: boolean;
  status: ProblemStatus;
  total_test_cases: number;
  prev_slug: string | null;
  next_slug: string | null;
}

export interface SqlCaseResult {
  case_index: number;
  case_name: string;
  status: SqlVerdict;
  runtime_ms: number;
  seed_sql: string;
  input_tables: SqlTableSnapshot[];
  expected_columns: string[] | null;
  expected_rows: (string | number | null)[][] | null;
  actual_columns: string[];
  actual_rows: (string | number | null)[][];
  error: string;
  passed: boolean | null;
  is_custom: boolean;
  truncated?: boolean;
}

export interface SqlRunResponse {
  status: SqlVerdict;
  runtime_ms: number;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  cases: SqlCaseResult[];
}

export interface SqlSubmitResponse {
  submission_id: number;
  status: SqlVerdict;
  runtime_ms: number;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  failed_case: SqlCaseResult | null;
  submitted_at: string;
  current_streak: number;
  longest_streak: number;
  newly_solved: boolean;
}

export interface SqlSubmission {
  id: number;
  profile_id: number;
  problem_id: number;
  problem_number: number | null;
  problem_slug: string | null;
  problem_title: string | null;
  problem_difficulty: Difficulty | null;
  query_sql: string;
  status: SqlVerdict;
  runtime_ms: number | null;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  failed_case: SqlCaseResult | null;
  submitted_at: string;
}

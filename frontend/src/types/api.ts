export type Language = "python" | "c" | "rust" | "java";
export type Difficulty = "Easy" | "Medium" | "Hard";
export type SourcePlatform = "LeetCode" | "HackerRank" | "CodeChef";
export type SqlSourcePlatform = string;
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
export type ShellTrack = "bash" | "git";
export type ShellGradeMode = "stdout" | "workspace" | "both";
export type ShellVerdict =
  | "Accepted"
  | "Wrong Answer"
  | "Runtime Error"
  | "Time Limit Exceeded"
  | "Constraint Violation";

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

export interface ShellToolItem {
  tool: string;
  label: string;
  command: string;
  available: boolean;
  version: string | null;
}

export interface ShellToolchainsInfo {
  bash: ShellToolItem;
  git: ShellToolItem;
  awk: ShellToolItem;
  sed: ShellToolItem;
  grep: ShellToolItem;
  sandbox_mode: "bubblewrap" | "rlimit_fallback";
  bwrap_available: boolean;
}

export interface ToolchainsResponse {
  toolchains: Record<Language, ToolchainInfo>;
  supported_languages: Language[];
  sqlite?: SqliteEngineInfo;
  shell?: ShellToolchainsInfo;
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
  system_design?: {
    difficulty: {
      Easy: { solved: number; available: number };
      Medium: { solved: number; available: number };
      Hard: { solved: number; available: number };
    };
    total_solved: number;
    total_available: number;
    total_target: number;
    languages: Record<Language, number>;
    topics: { name: string; solved: number; total: number }[];
    total_attempts: number;
    total_code_submissions: number;
    total_code_accepted: number;
  };
  bash?: {
    difficulty: {
      Easy: { solved: number; available: number; target: number };
      Medium: { solved: number; available: number; target: number };
      Hard: { solved: number; available: number; target: number };
    };
    total_solved: number;
    total_available: number;
    total_target: number;
    topics: { name: string; solved: number; total: number }[];
    total_submissions: number;
    total_accepted: number;
  };
  git?: {
    difficulty: {
      Easy: { solved: number; available: number; target: number };
      Medium: { solved: number; available: number; target: number };
      Hard: { solved: number; available: number; target: number };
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

// ---------------------------------------------------------------------------
// Dedicated System Design Section Types
// ---------------------------------------------------------------------------

export type SdReadiness = "Needs Review" | "Solid" | "Interview Ready";

export interface SdScaleSpec {
  label: string;
  value: string;
  detail?: string;
}

export interface SdCoreFocusItem {
  title: string;
  detail: string;
}

export interface SdRubricItem {
  id: string;
  category: string;
  text: string;
}

export interface SdProblemSummary {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  domains: string[];
  summary: string;
  scale_specs: SdScaleSpec[];
  topics: string[];
  status: ProblemStatus;
  design_completed: boolean;
  solved_languages: Language[];
  rubric_checked: number;
  rubric_total: number;
  readiness: SdReadiness | null;
  is_bookmarked: boolean;
}

export interface SdProblemListResponse {
  problems: SdProblemSummary[];
  total_count: number;
  counts: Record<string, number>;
  solved_counts: Record<string, number>;
  total_target: number;
  domains: TopicCount[];
  topics: TopicCount[];
}

export interface SdSampleCase {
  id: number;
  case_name: string;
  input_data: string;
  expected_output: string;
  is_sample: boolean;
  order_index: number;
}

export interface SdDraftState {
  doc_md: string | null;
  diagram_json: string | null;
  whiteboard_json: string | null;
  rubric_checks: string[];
}

export interface SdProblemDetail {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  domains: string[];
  summary: string;
  scale_specs: SdScaleSpec[];
  description_md: string;
  requirements: {
    functional: string[];
    non_functional: string[];
  };
  core_focus: SdCoreFocusItem[];
  curveball_md: string;
  mermaid_overview: string;
  mermaid_reference: string;
  reference_md: string;
  hints: string[];
  rubric: SdRubricItem[];
  starter_doc_md: string;
  starter_diagram: {
    nodes: {
      id: string;
      type: string;
      label: string;
      subtitle: string;
      x: number;
      y: number;
      width?: number;
      height?: number;
      color: "violet" | "sky" | "amber" | "emerald" | "rose" | "slate";
    }[];
    edges: {
      id: string;
      source: string;
      target: string;
      label: string;
      style: "solid" | "dashed" | "dotted";
      bidirectional?: boolean;
      curved?: boolean;
    }[];
  };
  code_prompt_md: string;
  time_limit_ms: number;
  topics: string[];
  templates: Partial<Record<Language, ProblemTemplate>>;
  sample_cases: SdSampleCase[];
  total_test_cases: number;
  draft: SdDraftState;
  code_drafts: Partial<Record<Language, string>>;
  notes_md: string;
  is_bookmarked: boolean;
  status: ProblemStatus;
  design_completed: boolean;
  solved_languages: Language[];
  latest_readiness: SdReadiness | null;
  prev_slug: string | null;
  next_slug: string | null;
}

export interface SdAttempt {
  id: number;
  profile_id: number;
  problem_id: number;
  problem_number: number;
  problem_slug: string;
  problem_title: string;
  problem_difficulty: Difficulty;
  problem_domains: string[];
  doc_md: string;
  diagram_json: string;
  whiteboard_json: string;
  rubric_checks: string[];
  checked_count: number;
  total_checks: number;
  readiness: SdReadiness;
  duration_sec: number;
  completed: boolean;
  submitted_at: string;
}

export interface SdAttemptSaveResponse {
  attempt_id: number;
  checked_count: number;
  total_checks: number;
  readiness: SdReadiness;
  completed: boolean;
  submitted_at: string;
  current_streak: number;
  longest_streak: number;
  newly_completed: boolean;
}

// ---------------------------------------------------------------------------
// Dedicated Bash & Git Tracks (Unified Workspace Judge)
// ---------------------------------------------------------------------------

export interface WorkspaceFileEntry {
  path: string;
  type: "dir" | "file" | "symlink";
  mode: string;
  size: number;
  preview?: string;
}

export interface GitSnapshot {
  initialized: boolean;
  graph: string;
  status: string;
  branches: string;
  tags: string;
  stashes: string;
}

export interface ShellProblemSummary {
  id: number;
  track: ShellTrack;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: string;
  source_url: string | null;
  grade_mode: ShellGradeMode;
  stdout_order_sensitive: boolean;
  topics: string[];
  status: ProblemStatus;
  is_bookmarked: boolean;
}

export interface ShellProblemListResponse {
  track: ShellTrack;
  problems: ShellProblemSummary[];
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

export interface ShellSampleCase {
  id: number;
  case_name: string;
  stdin_data: string | null;
  expected_stdout: string | null;
  files: WorkspaceFileEntry[];
  git: GitSnapshot | null;
  is_sample: boolean;
  order_index: number;
}

export interface ShellProblemDetail {
  id: number;
  track: ShellTrack;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: string;
  source_url: string | null;
  grade_mode: ShellGradeMode;
  stdout_order_sensitive: boolean;
  expected_exit_code: number;
  allow_nonzero_user_exit: boolean;
  time_limit_ms: number;
  description_md: string;
  constraints_md: string;
  constraints: {
    forbidden_patterns?: string[];
    required_patterns?: string[];
  };
  examples: ExampleItem[];
  hints: string[];
  starter_code: string;
  topics: string[];
  sample_cases: ShellSampleCase[];
  initial_workspace: {
    files: WorkspaceFileEntry[];
    git: GitSnapshot | null;
  };
  draft_code: string | null;
  notes_md: string;
  is_bookmarked: boolean;
  status: ProblemStatus;
  total_test_cases: number;
  prev_slug: string | null;
  next_slug: string | null;
}

export interface ShellCaseResult {
  case_index: number;
  case_name: string;
  status: ShellVerdict;
  runtime_ms: number;
  exit_code: number;
  stdin_data: string | null;
  expected_stdout: string | null;
  actual_stdout: string;
  stderr: string;
  verify_message: string | null;
  files_before: WorkspaceFileEntry[] | null;
  files_after: WorkspaceFileEntry[] | null;
  git_before: GitSnapshot | null;
  git_after: GitSnapshot | null;
  passed: boolean | null;
  is_custom: boolean;
}

export interface ShellRunResponse {
  status: ShellVerdict;
  runtime_ms: number;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  cases: ShellCaseResult[];
}

export interface ShellSubmitResponse {
  submission_id: number;
  status: ShellVerdict;
  runtime_ms: number;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  failed_case: ShellCaseResult | null;
  submitted_at: string;
  current_streak: number;
  longest_streak: number;
  newly_solved: boolean;
}

export interface ShellSubmission {
  id: number;
  profile_id: number;
  problem_id: number;
  track: ShellTrack;
  problem_number: number | null;
  problem_slug: string | null;
  problem_title: string | null;
  problem_difficulty: Difficulty | null;
  code: string;
  status: ShellVerdict;
  runtime_ms: number | null;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  failed_case: ShellCaseResult | null;
  submitted_at: string;
}

export interface SandboxResetResponse {
  ok: boolean;
  error: string | null;
  workspace_snapshot: WorkspaceFileEntry[];
  git_snapshot: GitSnapshot | null;
  commands_history: string[];
}

export interface SandboxExecResponse {
  stdout: string;
  stderr: string;
  exit_code: number;
  runtime_ms?: number;
  timed_out: boolean;
  workspace_snapshot: WorkspaceFileEntry[];
  git_snapshot: GitSnapshot | null;
  commands_history: string[];
}

// ---------------------------------------------------------------------------
// Phase 4: Learning — Spaced Repetition, Weak Topics, Timed DSA+SQL Mocks
// ---------------------------------------------------------------------------

export type LearningTrack = "dsa" | "sql" | "bash" | "git" | "sd";

export interface SrsCard {
  track: LearningTrack;
  problem_id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  topics: string[];
  href: string;
  repetitions: number;
  interval_days: number;
  ease_factor: number;
  due_date: string;
  days_overdue: number;
  last_reviewed_at: string | null;
  last_verdict: string | null;
  last_quality: number | null;
  lapses: number;
  suspended: boolean;
  total_attempts: number;
  accepted_attempts: number;
  reason: string;
}

export interface ReviewQueueResponse {
  today: string;
  summary: {
    due_now: number;
    overdue: number;
    due_this_week: number;
    total_tracked: number;
    mastered: number;
    struggling: number;
    by_track_due: Record<LearningTrack, number>;
  };
  due_cards: SrsCard[];
  upcoming_cards: SrsCard[];
}

export interface WeakTopicRecommendation {
  track: LearningTrack;
  problem_id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  href: string;
  reason: string;
}

export type WeakTopicStatus = "Needs Work" | "Rusty" | "Strong" | "Unexplored";

export interface WeakTopicItem {
  track: LearningTrack;
  topic: string;
  status: WeakTopicStatus;
  weakness_score: number;
  total_problems: number;
  solved_problems: number;
  attempted_problems: number;
  failed_only_problems: number;
  total_submissions: number;
  accepted_submissions: number;
  failed_submissions: number;
  acceptance_rate: number | null;
  solve_rate: number;
  due_review_count: number;
  last_practiced_at: string | null;
  recommended_problems: WeakTopicRecommendation[];
}

export interface WeakTopicsResponse {
  summary: {
    total_topics: number;
    needs_work_count: number;
    rusty_count: number;
    strong_count: number;
    unexplored_count: number;
    overall_acceptance_rate: number | null;
    weakest_topic: {
      track: LearningTrack;
      topic: string;
      status: WeakTopicStatus;
      weakness_score: number;
    } | null;
  };
  topics: WeakTopicItem[];
}

export type MockDifficultyMix = "balanced" | "easy" | "medium" | "hard" | "any";
export type MockSelectionMode = "smart" | "unsolved" | "weak_topics" | "due_review" | "random";

export interface MockSessionSummaryItem {
  id: number;
  title: string;
  duration_sec: number;
  difficulty_mix: MockDifficultyMix;
  selection_mode: MockSelectionMode;
  status: "in_progress" | "completed" | "abandoned";
  started_at: string;
  finished_at: string | null;
  elapsed_sec: number;
  remaining_sec: number;
  total_questions: number;
  solved_count: number;
  score_pct: number;
  dsa_count: number;
  sql_count: number;
  dsa_solved: number;
  sql_solved: number;
}

export interface MockDsaProblemPayload {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: string;
  description_md: string;
  constraints_md: string;
  examples: ExampleItem[];
  io_mode: "stdio" | "driver";
  time_limit_ms: number;
  memory_limit_mb: number;
  topics: string[];
  templates: Partial<Record<Language, ProblemTemplate>>;
  sample_cases: TestCase[];
  href: string;
}

export interface MockSqlProblemPayload {
  id: number;
  number: number;
  slug: string;
  title: string;
  difficulty: Difficulty;
  source: string;
  description_md: string;
  schema_sql: string;
  schema_meta: SqlTableSchema[];
  examples: ExampleItem[];
  starter_sql: string;
  order_sensitive: boolean;
  query_mode: "select" | "dml";
  time_limit_ms: number;
  topics: string[];
  sample_cases: SqlSampleCase[];
  href: string;
}

export interface MockSessionItem {
  id: number;
  order_index: number;
  track: "dsa" | "sql";
  problem_id: number;
  language: Language | null;
  code: string;
  attempts: number;
  best_status: string;
  passed_cases: number;
  total_cases: number;
  runtime_ms: number | null;
  solved_at: string | null;
  time_spent_sec: number;
  submission_id: number | null;
  problem: MockDsaProblemPayload | MockSqlProblemPayload;
}

export interface MockSessionTrackBreakdown {
  total: number;
  solved: number;
  attempted: number;
  passed_cases: number;
  total_cases: number;
}

export interface MockSessionDetail {
  id: number;
  profile_id: number;
  title: string;
  duration_sec: number;
  difficulty_mix: MockDifficultyMix;
  selection_mode: MockSelectionMode;
  status: "in_progress" | "completed" | "abandoned";
  started_at: string;
  finished_at: string | null;
  elapsed_sec: number;
  remaining_sec: number;
  total_questions: number;
  solved_count: number;
  score_pct: number;
  items: MockSessionItem[];
  summary: {
    solved_count: number;
    total_questions: number;
    score_pct: number;
    total_attempts: number;
    passed_cases: number;
    total_cases: number;
    case_pass_rate: number;
    elapsed_sec: number;
    duration_sec: number;
    by_track: {
      dsa: MockSessionTrackBreakdown;
      sql: MockSessionTrackBreakdown;
    };
    topics: {
      track: "dsa" | "sql";
      topic: string;
      total: number;
      solved: number;
      attempts: number;
    }[];
  };
}

export interface MockItemSubmitResponse {
  track: "dsa" | "sql";
  submission_id: number;
  status: Verdict | SqlVerdict;
  runtime_ms: number;
  passed_cases: number;
  total_cases: number;
  error_output: string | null;
  failed_case: unknown;
  submitted_at: string;
  current_streak: number;
  longest_streak: number;
  item_best_status: string;
  item_attempts: number;
  session_metrics: {
    status: "in_progress" | "completed" | "abandoned";
    elapsed_sec: number;
    remaining_sec: number;
    finished_at: string | null;
    total_questions: number;
    solved_count: number;
    score_pct: number;
  };
}

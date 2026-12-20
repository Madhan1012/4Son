"""Pydantic request/response models for 4Son REST API."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

Language = Literal["python", "c", "rust", "java"]
Difficulty = Literal["Easy", "Medium", "Hard"]
SourcePlatform = Literal["LeetCode", "HackerRank", "CodeChef"]
IoMode = Literal["stdio", "driver"]
Verdict = Literal[
    "Accepted",
    "Wrong Answer",
    "Time Limit Exceeded",
    "Compilation Error",
    "Runtime Error",
]


class ProfileOut(BaseModel):
    id: int
    username: str
    display_name: str
    avatar_color: str
    preferred_lang: Language
    current_streak: int
    longest_streak: int
    last_solved_date: str | None = None
    created_at: str


class ProfileCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=40, pattern=r"^[a-zA-Z0-9_-]+$")
    display_name: str = Field(..., min_length=1, max_length=60)
    avatar_color: str = Field(default="#ffa116", pattern=r"^#[0-9a-fA-F]{6}$")
    preferred_lang: Language = "python"


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=60)
    avatar_color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    preferred_lang: Language | None = None


class ExampleItem(BaseModel):
    input: str
    output: str
    explanation: str | None = None


class TemplateOut(BaseModel):
    language: Language
    starter_code: str
    has_driver: bool = False


class TestCaseOut(BaseModel):
    id: int
    input_data: str
    expected_output: str
    is_sample: bool
    order_index: int


class ProblemSummary(BaseModel):
    id: int
    number: int
    slug: str
    title: str
    difficulty: Difficulty
    source: SourcePlatform
    source_url: str | None = None
    topics: list[str]
    status: Literal["Solved", "Attempted", "Todo"]
    solved_languages: list[Language]
    is_bookmarked: bool


class ProblemListResponse(BaseModel):
    problems: list[ProblemSummary]
    total_count: int
    counts: dict[str, int]
    solved_counts: dict[str, int]
    topics: list[dict[str, Any]]


class ProblemDetail(BaseModel):
    id: int
    number: int
    slug: str
    title: str
    difficulty: Difficulty
    source: SourcePlatform
    source_url: str | None = None
    description_md: str
    constraints_md: str
    examples: list[ExampleItem]
    hints: list[str]
    io_mode: IoMode
    time_limit_ms: int
    memory_limit_mb: int
    topics: list[str]
    templates: dict[Language, TemplateOut]
    sample_cases: list[TestCaseOut]
    drafts: dict[Language, str]
    notes_md: str
    is_bookmarked: bool
    status: Literal["Solved", "Attempted", "Todo"]
    solved_languages: list[Language]
    total_test_cases: int


class CustomTestCase(BaseModel):
    input_data: str
    expected_output: str | None = None


class RunRequest(BaseModel):
    profile_id: int
    problem_id: int
    language: Language
    code: str
    custom_cases: list[CustomTestCase] | None = None


class SubmitRequest(BaseModel):
    profile_id: int
    problem_id: int
    language: Language
    code: str


class CaseResultOut(BaseModel):
    case_index: int
    status: Verdict
    runtime_ms: int
    input_data: str
    expected_output: str | None = None
    actual_output: str
    stderr: str = ""
    passed: bool | None = None
    is_custom: bool = False


class RunResponse(BaseModel):
    status: Verdict
    runtime_ms: int
    passed_cases: int
    total_cases: int
    compile_error: str | None = None
    cases: list[CaseResultOut]


class FailedCaseDetail(BaseModel):
    case_index: int
    input: str
    expected: str
    actual: str
    stdout: str
    stderr: str = ""


class SubmitResponse(BaseModel):
    submission_id: int
    status: Verdict
    runtime_ms: int
    passed_cases: int
    total_cases: int
    error_output: str | None = None
    failed_case: FailedCaseDetail | None = None
    submitted_at: str
    current_streak: int
    longest_streak: int
    newly_solved: bool = False


class DraftSaveRequest(BaseModel):
    profile_id: int
    problem_id: int
    language: Language
    code: str


class NotesSaveRequest(BaseModel):
    profile_id: int
    problem_id: int
    notes_md: str | None = None
    is_bookmarked: bool | None = None


class SubmissionOut(BaseModel):
    id: int
    profile_id: int
    problem_id: int
    problem_number: int | None = None
    problem_slug: str | None = None
    problem_title: str | None = None
    problem_difficulty: Difficulty | None = None
    language: Language
    code: str
    status: Verdict
    runtime_ms: int | None = None
    passed_cases: int
    total_cases: int
    error_output: str | None = None
    failed_case: dict[str, Any] | None = None
    submitted_at: str


class ImportTemplateIn(BaseModel):
    starter_code: str
    driver_code: str | None = None
    reference_solution: str | None = None


class ImportTestCaseIn(BaseModel):
    input: str
    expected_output: str
    is_sample: bool = False


class ImportProblemIn(BaseModel):
    number: int
    slug: str
    title: str
    difficulty: Difficulty
    source: SourcePlatform
    source_url: str | None = None
    topics: list[str] = Field(default_factory=list)
    io_mode: IoMode = "stdio"
    time_limit_ms: int = 2000
    memory_limit_mb: int = 256
    description_md: str
    constraints_md: str
    examples: list[ExampleItem] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    templates: dict[Language, ImportTemplateIn]
    test_cases: list[ImportTestCaseIn]

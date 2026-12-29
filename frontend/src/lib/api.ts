import type {
  Language,
  LearningTrack,
  MockDifficultyMix,
  MockItemSubmitResponse,
  MockSelectionMode,
  MockSessionDetail,
  MockSessionSummaryItem,
  ProblemDetail,
  ProblemListResponse,
  Profile,
  ProfileStats,
  ReviewQueueResponse,
  RunResponse,
  SandboxExecResponse,
  SandboxResetResponse,
  SdAttempt,
  SdAttemptSaveResponse,
  SdProblemDetail,
  SdProblemListResponse,
  SdReadiness,
  ShellProblemDetail,
  ShellProblemListResponse,
  ShellRunResponse,
  ShellSubmission,
  ShellSubmitResponse,
  ShellTrack,
  SqlProblemDetail,
  SqlProblemListResponse,
  SqlRunResponse,
  SqlSubmission,
  SqlSubmitResponse,
  Submission,
  SubmitResponse,
  ToolchainsResponse,
  WeakTopicsResponse,
} from "../types/api";

// Lightweight TTL cache for instant back/forward navigation & hover prefetching
interface CacheEntry<T> {
  data: T;
  expiresAt: number;
}

const CACHE_TTL_MS = 15_000;
const responseCache = new Map<string, CacheEntry<unknown>>();
const inflightRequests = new Map<string, Promise<unknown>>();

export const HOST_UNREACHABLE_MESSAGE =
  "Cannot reach the 4Son host. Make sure your Linux machine is awake, Tailscale is connected, and the server (make serve-tailnet or make start) is running.";

export class HostUnreachableError extends Error {
  constructor(message = HOST_UNREACHABLE_MESSAGE) {
    super(message);
    this.name = "HostUnreachableError";
  }
}

type HostStatusListener = (status: { reachable: boolean; message: string | null }) => void;
const hostStatusListeners = new Set<HostStatusListener>();

export function onHostStatusChange(listener: HostStatusListener): () => void {
  hostStatusListeners.add(listener);
  return () => {
    hostStatusListeners.delete(listener);
  };
}

function emitHostStatus(reachable: boolean, message: string | null = null): void {
  for (const listener of hostStatusListeners) {
    listener({ reachable, message });
  }
}

export function invalidateApiCache(prefix?: string): void {
  if (!prefix) {
    responseCache.clear();
    return;
  }
  for (const key of responseCache.keys()) {
    if (key.startsWith(prefix)) {
      responseCache.delete(key);
    }
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, {
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      ...init,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    const msg =
      typeof navigator !== "undefined" && navigator.onLine === false
        ? "You appear to be offline. Reconnect to your network or Tailscale to reach the 4Son host."
        : HOST_UNREACHABLE_MESSAGE;
    emitHostStatus(false, msg);
    throw new HostUnreachableError(msg);
  }

  // 502 Bad Gateway / 504 Gateway Timeout from tailscale serve or reverse proxy
  // mean the upstream 4Son backend process is down or unreachable.
  if (res.status === 502 || res.status === 504) {
    emitHostStatus(false, HOST_UNREACHABLE_MESSAGE);
    throw new HostUnreachableError(HOST_UNREACHABLE_MESSAGE);
  }

  emitHostStatus(true, null);

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
        detail = body.detail[0].msg;
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

async function cachedGet<T>(url: string, ttlMs = CACHE_TTL_MS): Promise<T> {
  const now = Date.now();
  const hit = responseCache.get(url);
  if (hit && hit.expiresAt > now) {
    return hit.data as T;
  }
  const pending = inflightRequests.get(url);
  if (pending) {
    return pending as Promise<T>;
  }
  const promise = request<T>(url)
    .then((data) => {
      responseCache.set(url, { data, expiresAt: Date.now() + ttlMs });
      return data;
    })
    .finally(() => {
      inflightRequests.delete(url);
    });
  inflightRequests.set(url, promise);
  return promise;
}

export const api = {
  getToolchains: (refresh = false) =>
    refresh
      ? request<ToolchainsResponse>("/api/system/toolchains?refresh=true")
      : cachedGet<ToolchainsResponse>("/api/system/toolchains", 60_000),

  getProfiles: () => request<Profile[]>("/api/profiles"),

  createProfile: async (payload: {
    username: string;
    display_name: string;
    avatar_color: string;
    preferred_lang: Language;
  }) => {
    const res = await request<Profile>("/api/profiles", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    invalidateApiCache();
    return res;
  },

  updateProfile: async (
    id: number,
    payload: Partial<Pick<Profile, "display_name" | "avatar_color" | "preferred_lang">>
  ) => {
    const res = await request<Profile>(`/api/profiles/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    invalidateApiCache(`/api/profiles/${id}`);
    return res;
  },

  getProfileStats: (id: number, year?: number | null) => {
    const qs = year ? `?year=${year}` : "";
    return cachedGet<ProfileStats>(`/api/profiles/${id}/stats${qs}`, 10_000);
  },

  getProblems: (
    params: {
      profile_id: number;
      difficulty?: string;
      source?: string;
      topic?: string;
      status?: string;
      search?: string;
      bookmarked?: boolean;
    },
    signal?: AbortSignal
  ) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.source) qs.set("source", params.source);
    if (params.topic) qs.set("topic", params.topic);
    if (params.status) qs.set("status", params.status);
    if (params.search) qs.set("search", params.search);
    if (params.bookmarked) qs.set("bookmarked", "true");
    const url = `/api/problems?${qs.toString()}`;
    if (signal) {
      return request<ProblemListResponse>(url, { signal });
    }
    return cachedGet<ProblemListResponse>(url, 12_000);
  },

  getRandomProblem: (params: {
    profile_id: number;
    difficulty?: string;
    source?: string;
    topic?: string;
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.source) qs.set("source", params.source);
    if (params.topic) qs.set("topic", params.topic);
    return request<{ slug: string; number: number; title: string; difficulty: string }>(
      `/api/problems/random?${qs.toString()}`
    );
  },

  getProblemDetail: (slug: string, profileId: number, forceFresh = false) => {
    const url = `/api/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    if (forceFresh) {
      responseCache.delete(url);
      return request<ProblemDetail>(url);
    }
    return cachedGet<ProblemDetail>(url, 20_000);
  },

  prefetchProblemDetail: (slug: string, profileId: number) => {
    const url = `/api/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    void cachedGet<ProblemDetail>(url, 20_000).catch(() => {});
  },

  runCode: (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
    custom_cases?: { input_data: string; expected_output?: string | null }[];
  }) =>
    request<RunResponse>("/api/execute/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  submitCode: async (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
  }) => {
    const res = await request<SubmitResponse>("/api/execute/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/problems");
    invalidateApiCache(`/api/profiles/${payload.profile_id}`);
    return res;
  },

  saveDraft: async (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
  }) => {
    const res = await request<{ saved: boolean; updated_at: string }>("/api/drafts", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/problems/");
    return res;
  },

  saveNotes: async (payload: {
    profile_id: number;
    problem_id: number;
    notes_md?: string;
    is_bookmarked?: boolean;
  }) => {
    const res = await request<{
      saved: boolean;
      notes_md: string;
      is_bookmarked: boolean;
      updated_at: string;
    }>("/api/notes", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/problems");
    return res;
  },

  getSubmissions: (params: { profile_id: number; problem_id?: number; limit?: number }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.problem_id !== undefined) qs.set("problem_id", String(params.problem_id));
    if (params.limit !== undefined) qs.set("limit", String(params.limit));
    return request<Submission[]>(`/api/submissions?${qs.toString()}`);
  },

  // --- Dedicated SQL Practice Section ---
  getSqlProblems: (
    params: {
      profile_id: number;
      difficulty?: string;
      source?: string;
      topic?: string;
      status?: string;
      search?: string;
      bookmarked?: boolean;
    },
    signal?: AbortSignal
  ) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.source) qs.set("source", params.source);
    if (params.topic) qs.set("topic", params.topic);
    if (params.status) qs.set("status", params.status);
    if (params.search) qs.set("search", params.search);
    if (params.bookmarked) qs.set("bookmarked", "true");
    const url = `/api/sql/problems?${qs.toString()}`;
    if (signal) return request<SqlProblemListResponse>(url, { signal });
    return cachedGet<SqlProblemListResponse>(url, 12_000);
  },

  getRandomSqlProblem: (params: {
    profile_id: number;
    difficulty?: string;
    source?: string;
    topic?: string;
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.source) qs.set("source", params.source);
    if (params.topic) qs.set("topic", params.topic);
    return request<{ slug: string; number: number; title: string; difficulty: string }>(
      `/api/sql/problems/random?${qs.toString()}`
    );
  },

  getSqlProblemDetail: (slug: string, profileId: number, forceFresh = false) => {
    const url = `/api/sql/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    if (forceFresh) {
      responseCache.delete(url);
      return request<SqlProblemDetail>(url);
    }
    return cachedGet<SqlProblemDetail>(url, 20_000);
  },

  prefetchSqlProblemDetail: (slug: string, profileId: number) => {
    const url = `/api/sql/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    void cachedGet<SqlProblemDetail>(url, 20_000).catch(() => {});
  },

  runSqlQuery: (payload: {
    profile_id: number;
    problem_id: number;
    query_sql: string;
    custom_cases?: {
      case_name: string;
      seed_sql: string;
      expected_columns?: string[] | null;
      expected_rows?: (string | number | null)[][] | null;
    }[];
  }) =>
    request<SqlRunResponse>("/api/sql/execute/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  submitSqlQuery: async (payload: {
    profile_id: number;
    problem_id: number;
    query_sql: string;
  }) => {
    const res = await request<SqlSubmitResponse>("/api/sql/execute/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/sql/problems");
    invalidateApiCache(`/api/profiles/${payload.profile_id}`);
    return res;
  },

  saveSqlDraft: async (payload: {
    profile_id: number;
    problem_id: number;
    query_sql: string;
  }) => {
    const res = await request<{ saved: boolean; updated_at: string }>("/api/sql/drafts", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/sql/problems/");
    return res;
  },

  saveSqlNotes: async (payload: {
    profile_id: number;
    problem_id: number;
    notes_md?: string;
    is_bookmarked?: boolean;
  }) => {
    const res = await request<{
      saved: boolean;
      notes_md: string;
      is_bookmarked: boolean;
      updated_at: string;
    }>("/api/sql/notes", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/sql/problems");
    return res;
  },

  getSqlSubmissions: (params: { profile_id: number; problem_id?: number; limit?: number }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.problem_id !== undefined) qs.set("problem_id", String(params.problem_id));
    if (params.limit !== undefined) qs.set("limit", String(params.limit));
    return request<SqlSubmission[]>(`/api/sql/submissions?${qs.toString()}`);
  },

  // --- Dedicated System Design Section ---
  getSdProblems: (
    params: {
      profile_id: number;
      difficulty?: string;
      domain?: string;
      topic?: string;
      status?: string;
      search?: string;
      bookmarked?: boolean;
    },
    signal?: AbortSignal
  ) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.domain) qs.set("domain", params.domain);
    if (params.topic) qs.set("topic", params.topic);
    if (params.status) qs.set("status", params.status);
    if (params.search) qs.set("search", params.search);
    if (params.bookmarked) qs.set("bookmarked", "true");
    const url = `/api/system-design/problems?${qs.toString()}`;
    if (signal) return request<SdProblemListResponse>(url, { signal });
    return cachedGet<SdProblemListResponse>(url, 12_000);
  },

  getRandomSdProblem: (params: {
    profile_id: number;
    difficulty?: string;
    domain?: string;
    topic?: string;
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.domain) qs.set("domain", params.domain);
    if (params.topic) qs.set("topic", params.topic);
    return request<{ slug: string; number: number; title: string; difficulty: string }>(
      `/api/system-design/problems/random?${qs.toString()}`
    );
  },

  getSdProblemDetail: (slug: string, profileId: number, forceFresh = false) => {
    const url = `/api/system-design/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    if (forceFresh) {
      responseCache.delete(url);
      return request<SdProblemDetail>(url);
    }
    return cachedGet<SdProblemDetail>(url, 20_000);
  },

  prefetchSdProblemDetail: (slug: string, profileId: number) => {
    const url = `/api/system-design/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    void cachedGet<SdProblemDetail>(url, 20_000).catch(() => {});
  },

  saveSdDraft: async (payload: {
    profile_id: number;
    problem_id: number;
    doc_md?: string;
    diagram_json?: string;
    whiteboard_json?: string;
    rubric_checks?: string[];
  }) => {
    const res = await request<{ saved: boolean; updated_at: string }>(
      "/api/system-design/drafts",
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    );
    invalidateApiCache("/api/system-design/problems");
    return res;
  },

  saveSdCodeDraft: async (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
  }) => {
    const res = await request<{ saved: boolean; updated_at: string }>(
      "/api/system-design/code-drafts",
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    );
    invalidateApiCache("/api/system-design/problems/");
    return res;
  },

  saveSdNotes: async (payload: {
    profile_id: number;
    problem_id: number;
    notes_md?: string;
    is_bookmarked?: boolean;
  }) => {
    const res = await request<{
      saved: boolean;
      notes_md: string;
      is_bookmarked: boolean;
      updated_at: string;
    }>("/api/system-design/notes", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/system-design/problems");
    return res;
  },

  recordSdAttempt: async (payload: {
    profile_id: number;
    problem_id: number;
    doc_md: string;
    diagram_json: string;
    whiteboard_json: string;
    rubric_checks: string[];
    readiness: SdReadiness;
    duration_sec: number;
    completed: boolean;
  }) => {
    const res = await request<SdAttemptSaveResponse>("/api/system-design/attempts", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/system-design/problems");
    invalidateApiCache(`/api/profiles/${payload.profile_id}`);
    return res;
  },

  getSdAttempts: (params: { profile_id: number; problem_id?: number; limit?: number }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.problem_id !== undefined) qs.set("problem_id", String(params.problem_id));
    if (params.limit !== undefined) qs.set("limit", String(params.limit));
    return request<SdAttempt[]>(`/api/system-design/attempts?${qs.toString()}`);
  },

  runSdCode: (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
    custom_cases?: { input_data: string; expected_output?: string | null }[];
  }) =>
    request<RunResponse>("/api/system-design/execute/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  submitSdCode: async (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
  }) => {
    const res = await request<SubmitResponse>("/api/system-design/execute/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/system-design/problems");
    invalidateApiCache(`/api/profiles/${payload.profile_id}`);
    return res;
  },

  getSdSubmissions: (params: {
    profile_id: number;
    problem_id?: number;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.problem_id !== undefined) qs.set("problem_id", String(params.problem_id));
    if (params.limit !== undefined) qs.set("limit", String(params.limit));
    return request<Submission[]>(`/api/system-design/submissions?${qs.toString()}`);
  },

  // --- Dedicated Bash & Git Tracks ---
  getShellProblems: (
    params: {
      track: ShellTrack;
      profile_id: number;
      difficulty?: string;
      source?: string;
      topic?: string;
      status?: string;
      search?: string;
      bookmarked?: boolean;
    },
    signal?: AbortSignal
  ) => {
    const qs = new URLSearchParams();
    qs.set("track", params.track);
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.source) qs.set("source", params.source);
    if (params.topic) qs.set("topic", params.topic);
    if (params.status) qs.set("status", params.status);
    if (params.search) qs.set("search", params.search);
    if (params.bookmarked) qs.set("bookmarked", "true");
    const url = `/api/shell/problems?${qs.toString()}`;
    if (signal) return request<ShellProblemListResponse>(url, { signal });
    return cachedGet<ShellProblemListResponse>(url, 12_000);
  },

  getRandomShellProblem: (params: {
    track: ShellTrack;
    profile_id: number;
    difficulty?: string;
    source?: string;
    topic?: string;
  }) => {
    const qs = new URLSearchParams();
    qs.set("track", params.track);
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.source) qs.set("source", params.source);
    if (params.topic) qs.set("topic", params.topic);
    return request<{
      slug: string;
      track: ShellTrack;
      number: number;
      title: string;
      difficulty: string;
    }>(`/api/shell/problems/random?${qs.toString()}`);
  },

  getShellProblemDetail: (slug: string, profileId: number, forceFresh = false) => {
    const url = `/api/shell/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    if (forceFresh) {
      responseCache.delete(url);
      return request<ShellProblemDetail>(url);
    }
    return cachedGet<ShellProblemDetail>(url, 20_000);
  },

  prefetchShellProblemDetail: (slug: string, profileId: number) => {
    const url = `/api/shell/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`;
    void cachedGet<ShellProblemDetail>(url, 20_000).catch(() => {});
  },

  runShellCode: (payload: {
    profile_id: number;
    problem_id: number;
    code: string;
    custom_cases?: {
      case_name: string;
      sample_case_id?: number | null;
      stdin_data?: string | null;
    }[];
  }) =>
    request<ShellRunResponse>("/api/shell/execute/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  submitShellCode: async (payload: {
    profile_id: number;
    problem_id: number;
    code: string;
  }) => {
    const res = await request<ShellSubmitResponse>("/api/shell/execute/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/shell/problems");
    invalidateApiCache(`/api/profiles/${payload.profile_id}`);
    return res;
  },

  saveShellDraft: async (payload: {
    profile_id: number;
    problem_id: number;
    code: string;
  }) => {
    const res = await request<{ saved: boolean; updated_at: string }>(
      "/api/shell/drafts",
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    );
    invalidateApiCache("/api/shell/problems/");
    return res;
  },

  saveShellNotes: async (payload: {
    profile_id: number;
    problem_id: number;
    notes_md?: string;
    is_bookmarked?: boolean;
  }) => {
    const res = await request<{
      saved: boolean;
      notes_md: string;
      is_bookmarked: boolean;
      updated_at: string;
    }>("/api/shell/notes", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    invalidateApiCache("/api/shell/problems");
    return res;
  },

  getShellSubmissions: (params: {
    profile_id: number;
    problem_id?: number;
    track?: ShellTrack;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.problem_id !== undefined) qs.set("problem_id", String(params.problem_id));
    if (params.track !== undefined) qs.set("track", params.track);
    if (params.limit !== undefined) qs.set("limit", String(params.limit));
    return request<ShellSubmission[]>(`/api/shell/submissions?${qs.toString()}`);
  },

  resetShellSandbox: (payload: { profile_id: number; problem_id: number }) =>
    request<SandboxResetResponse>("/api/shell/sandbox/reset", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  execShellSandbox: (payload: {
    profile_id: number;
    problem_id: number;
    command: string;
  }) =>
    request<SandboxExecResponse>("/api/shell/sandbox/exec", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // --- Phase 4: Learning (Spaced Repetition, Weak Topics, Timed Mocks) ---
  getReviewQueue: (params: {
    profile_id: number;
    track?: LearningTrack | "all";
    include_suspended?: boolean;
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.track) qs.set("track", params.track);
    if (params.include_suspended) qs.set("include_suspended", "true");
    return request<ReviewQueueResponse>(`/api/learning/reviews?${qs.toString()}`);
  },

  rateReviewCard: (payload: {
    profile_id: number;
    track: LearningTrack;
    problem_id: number;
    quality: 1 | 3 | 4 | 5;
  }) =>
    request<{ status: string; card: Record<string, unknown> }>(
      "/api/learning/reviews/rate",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  suspendReviewCard: (payload: {
    profile_id: number;
    track: LearningTrack;
    problem_id: number;
    suspended: boolean;
  }) =>
    request<{ status: string; suspended: boolean }>("/api/learning/reviews/suspend", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getWeakTopics: (params: {
    profile_id: number;
    track?: LearningTrack | "all";
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.track) qs.set("track", params.track);
    return request<WeakTopicsResponse>(`/api/learning/weak-topics?${qs.toString()}`);
  },

  getMockSessions: (params: { profile_id: number; limit?: number }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.limit) qs.set("limit", String(params.limit));
    return request<{ sessions: MockSessionSummaryItem[] }>(
      `/api/learning/mocks?${qs.toString()}`
    );
  },

  createMockSession: (payload: {
    profile_id: number;
    title?: string;
    dsa_count: number;
    sql_count: number;
    duration_min: number;
    difficulty_mix?: MockDifficultyMix;
    selection_mode?: MockSelectionMode;
    focus_topics?: string[];
  }) =>
    request<MockSessionDetail>("/api/learning/mocks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getMockSession: (sessionId: number) =>
    request<MockSessionDetail>(`/api/learning/mocks/${sessionId}`),

  saveMockItemDraft: (
    sessionId: number,
    itemId: number,
    payload: { code: string; language?: Language | null; time_spent_sec?: number }
  ) =>
    request<{ saved: boolean }>(
      `/api/learning/mocks/${sessionId}/items/${itemId}/draft`,
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    ),

  runMockItem: (
    sessionId: number,
    itemId: number,
    payload: {
      code: string;
      language?: Language | null;
      custom_cases?: { input_data: string; expected_output?: string | null }[];
      custom_sql_cases?: {
        case_name: string;
        seed_sql: string;
        expected_columns?: string[] | null;
        expected_rows?: (string | number | null)[][] | null;
      }[];
    }
  ) =>
    request<
      | ({ track: "dsa" } & RunResponse)
      | ({ track: "sql" } & SqlRunResponse)
    >(`/api/learning/mocks/${sessionId}/items/${itemId}/run`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  submitMockItem: async (
    sessionId: number,
    itemId: number,
    payload: { code: string; language?: Language | null; time_spent_sec?: number }
  ) => {
    const res = await request<MockItemSubmitResponse>(
      `/api/learning/mocks/${sessionId}/items/${itemId}/submit`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
    invalidateApiCache("/api/problems");
    invalidateApiCache("/api/sql/problems");
    invalidateApiCache("/api/profiles");
    return res;
  },

  finishMockSession: (sessionId: number) =>
    request<MockSessionDetail>(`/api/learning/mocks/${sessionId}/finish`, {
      method: "POST",
    }),
};

export const LANGUAGE_META: Record<
  Language,
  { label: string; short: string; monacoId: string; fileExt: string; color: string }
> = {
  python: {
    label: "Python",
    short: "Py",
    monacoId: "python",
    fileExt: "solution.py",
    color: "#3b82f6",
  },
  c: {
    label: "C",
    short: "C",
    monacoId: "c",
    fileExt: "main.c",
    color: "#a855f7",
  },
  rust: {
    label: "Rust",
    short: "Rs",
    monacoId: "rust",
    fileExt: "main.rs",
    color: "#f97316",
  },
  java: {
    label: "Java",
    short: "Jv",
    monacoId: "java",
    fileExt: "Main.java",
    color: "#ef4444",
  },
};

export function localTodayIso(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

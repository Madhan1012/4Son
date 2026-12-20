import type {
  Language,
  ProblemDetail,
  ProblemListResponse,
  Profile,
  ProfileStats,
  RunResponse,
  SqlProblemDetail,
  SqlProblemListResponse,
  SqlRunResponse,
  SqlSubmission,
  SqlSubmitResponse,
  Submission,
  SubmitResponse,
  ToolchainsResponse,
} from "../types/api";

// Lightweight TTL cache for instant back/forward navigation & hover prefetching
interface CacheEntry<T> {
  data: T;
  expiresAt: number;
}

const CACHE_TTL_MS = 15_000;
const responseCache = new Map<string, CacheEntry<unknown>>();
const inflightRequests = new Map<string, Promise<unknown>>();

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
  const res = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });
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

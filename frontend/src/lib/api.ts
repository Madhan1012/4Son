import type {
  Language,
  ProblemDetail,
  ProblemListResponse,
  Profile,
  ProfileStats,
  RunResponse,
  Submission,
  SubmitResponse,
  ToolchainsResponse,
} from "../types/api";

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

export const api = {
  getToolchains: (refresh = false) =>
    request<ToolchainsResponse>(`/api/system/toolchains${refresh ? "?refresh=true" : ""}`),

  getProfiles: () => request<Profile[]>("/api/profiles"),

  createProfile: (payload: {
    username: string;
    display_name: string;
    avatar_color: string;
    preferred_lang: Language;
  }) =>
    request<Profile>("/api/profiles", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateProfile: (
    id: number,
    payload: Partial<Pick<Profile, "display_name" | "avatar_color" | "preferred_lang">>
  ) =>
    request<Profile>(`/api/profiles/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  getProfileStats: (id: number, year?: number | null) => {
    const qs = year ? `?year=${year}` : "";
    return request<ProfileStats>(`/api/profiles/${id}/stats${qs}`);
  },

  getProblems: (params: {
    profile_id: number;
    difficulty?: string;
    source?: string;
    topic?: string;
    status?: string;
    search?: string;
    bookmarked?: boolean;
  }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.difficulty) qs.set("difficulty", params.difficulty);
    if (params.source) qs.set("source", params.source);
    if (params.topic) qs.set("topic", params.topic);
    if (params.status) qs.set("status", params.status);
    if (params.search) qs.set("search", params.search);
    if (params.bookmarked) qs.set("bookmarked", "true");
    return request<ProblemListResponse>(`/api/problems?${qs.toString()}`);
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

  getProblemDetail: (slug: string, profileId: number) =>
    request<ProblemDetail>(`/api/problems/${encodeURIComponent(slug)}?profile_id=${profileId}`),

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

  submitCode: (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
  }) =>
    request<SubmitResponse>("/api/execute/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  saveDraft: (payload: {
    profile_id: number;
    problem_id: number;
    language: Language;
    code: string;
  }) =>
    request<{ saved: boolean; updated_at: string }>("/api/drafts", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  saveNotes: (payload: {
    profile_id: number;
    problem_id: number;
    notes_md?: string;
    is_bookmarked?: boolean;
  }) =>
    request<{ saved: boolean; notes_md: string; is_bookmarked: boolean; updated_at: string }>(
      "/api/notes",
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    ),

  getSubmissions: (params: { profile_id: number; problem_id?: number; limit?: number }) => {
    const qs = new URLSearchParams();
    qs.set("profile_id", String(params.profile_id));
    if (params.problem_id !== undefined) qs.set("problem_id", String(params.problem_id));
    if (params.limit !== undefined) qs.set("limit", String(params.limit));
    return request<Submission[]>(`/api/submissions?${qs.toString()}`);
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

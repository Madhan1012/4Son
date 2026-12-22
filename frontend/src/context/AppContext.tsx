import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, invalidateApiCache, localTodayIso } from "../lib/api";
import type {
  Language,
  Profile,
  ShellToolchainsInfo,
  SqliteEngineInfo,
  ToolchainInfo,
} from "../types/api";

export type Theme = "light" | "dark" | "oled";

interface AppContextValue {
  profiles: Profile[];
  activeProfile: Profile | null;
  loadingProfiles: boolean;
  toolchains: Record<Language, ToolchainInfo> | null;
  sqliteEngine: SqliteEngineInfo | null;
  shellToolchains: ShellToolchainsInfo | null;
  theme: Theme;
  solvedToday: boolean;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
  switchProfile: (profileId: number) => void;
  createProfile: (payload: {
    username: string;
    display_name: string;
    avatar_color: string;
    preferred_lang: Language;
  }) => Promise<Profile>;
  updateActiveProfile: (
    payload: Partial<Pick<Profile, "display_name" | "avatar_color" | "preferred_lang">>
  ) => Promise<void>;
  refreshProfiles: () => Promise<void>;
  refreshToolchains: (force?: boolean) => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

const PROFILE_STORAGE_KEY = "4son_active_profile_id";
const THEME_STORAGE_KEY = "4son_theme";

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [activeProfileId, setActiveProfileId] = useState<number | null>(() => {
    const saved = localStorage.getItem(PROFILE_STORAGE_KEY);
    return saved ? Number(saved) : null;
  });
  const [loadingProfiles, setLoadingProfiles] = useState(true);
  const [toolchains, setToolchains] = useState<Record<Language, ToolchainInfo> | null>(null);
  const [sqliteEngine, setSqliteEngine] = useState<SqliteEngineInfo | null>(null);
  const [shellToolchains, setShellToolchains] = useState<ShellToolchainsInfo | null>(null);
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "light" || saved === "dark" || saved === "oled") return saved;
    return "dark";
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "light") {
      root.classList.remove("dark", "oled");
    } else if (theme === "oled") {
      root.classList.add("dark", "oled");
    } else {
      root.classList.add("dark");
      root.classList.remove("oled");
    }
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "light" ? "dark" : prev === "dark" ? "oled" : "light"));
  }, []);

  const refreshProfiles = useCallback(async () => {
    try {
      const list = await api.getProfiles();
      setProfiles(list);
      setActiveProfileId((prev) => {
        if (prev && list.some((p) => p.id === prev)) return prev;
        const firstId = list[0]?.id ?? null;
        if (firstId !== null) localStorage.setItem(PROFILE_STORAGE_KEY, String(firstId));
        return firstId;
      });
    } finally {
      setLoadingProfiles(false);
    }
  }, []);

  const refreshToolchains = useCallback(async (force = false) => {
    try {
      const res = await api.getToolchains(force);
      setToolchains(res.toolchains);
      if (res.sqlite) setSqliteEngine(res.sqlite);
      if (res.shell) setShellToolchains(res.shell);
    } catch {
      // keep previous state on transient error
    }
  }, []);

  useEffect(() => {
    void refreshProfiles();
    void refreshToolchains(false);
  }, [refreshProfiles, refreshToolchains]);

  const switchProfile = useCallback((profileId: number) => {
    invalidateApiCache();
    setActiveProfileId(profileId);
    localStorage.setItem(PROFILE_STORAGE_KEY, String(profileId));
  }, []);

  const createProfile = useCallback(
    async (payload: {
      username: string;
      display_name: string;
      avatar_color: string;
      preferred_lang: Language;
    }) => {
      const created = await api.createProfile(payload);
      setProfiles((prev) => [...prev, created]);
      setActiveProfileId(created.id);
      localStorage.setItem(PROFILE_STORAGE_KEY, String(created.id));
      return created;
    },
    []
  );

  const updateActiveProfile = useCallback(
    async (
      payload: Partial<Pick<Profile, "display_name" | "avatar_color" | "preferred_lang">>
    ) => {
      if (!activeProfileId) return;
      const updated = await api.updateProfile(activeProfileId, payload);
      setProfiles((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
    },
    [activeProfileId]
  );

  const activeProfile =
    profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null;
  const solvedToday = Boolean(
    activeProfile?.last_solved_date && activeProfile.last_solved_date === localTodayIso()
  );

  return (
    <AppContext.Provider
      value={{
        profiles,
        activeProfile,
        loadingProfiles,
        toolchains,
        sqliteEngine,
        shellToolchains,
        theme,
        solvedToday,
        setTheme,
        toggleTheme,
        switchProfile,
        createProfile,
        updateActiveProfile,
        refreshProfiles,
        refreshToolchains,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}

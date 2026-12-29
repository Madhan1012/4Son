import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  api,
  HOST_UNREACHABLE_MESSAGE,
  invalidateApiCache,
  localTodayIso,
  onHostStatusChange,
} from "../lib/api";
import type {
  Language,
  Profile,
  ShellToolchainsInfo,
  SqliteEngineInfo,
  ToolchainInfo,
} from "../types/api";

export type Theme = "light" | "dark" | "oled";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

interface AppContextValue {
  profiles: Profile[];
  activeProfile: Profile | null;
  loadingProfiles: boolean;
  toolchains: Record<Language, ToolchainInfo> | null;
  sqliteEngine: SqliteEngineInfo | null;
  shellToolchains: ShellToolchainsInfo | null;
  theme: Theme;
  solvedToday: boolean;
  hostReachable: boolean;
  hostError: string | null;
  checkingHost: boolean;
  canInstallApp: boolean;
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
  retryConnection: () => Promise<void>;
  promptInstallApp: () => Promise<void>;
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
  const [hostReachable, setHostReachable] = useState<boolean>(
    typeof navigator === "undefined" ? true : navigator.onLine
  );
  const [hostError, setHostError] = useState<string | null>(
    typeof navigator !== "undefined" && navigator.onLine === false
      ? "You appear to be offline. Reconnect to your network or Tailscale to reach the 4Son host."
      : null
  );
  const [checkingHost, setCheckingHost] = useState(false);
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);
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

    const metaTheme = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.content = theme === "light" ? "#e9edf4" : theme === "oled" ? "#000000" : "#1a1a1a";
    }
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
    } catch {
      // Host reachability banner handles network errors cleanly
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
      // keep previous state on transient error; HostStatusBanner shows unreachable state
    }
  }, []);

  const retryConnection = useCallback(async () => {
    setCheckingHost(true);
    invalidateApiCache();
    try {
      const res = await api.getToolchains(true);
      setToolchains(res.toolchains);
      if (res.sqlite) setSqliteEngine(res.sqlite);
      if (res.shell) setShellToolchains(res.shell);
      setHostReachable(true);
      setHostError(null);
      await refreshProfiles();
    } catch (err) {
      setHostReachable(false);
      setHostError(err instanceof Error ? err.message : HOST_UNREACHABLE_MESSAGE);
    } finally {
      setCheckingHost(false);
    }
  }, [refreshProfiles]);

  useEffect(() => {
    void refreshProfiles();
    void refreshToolchains(false);
  }, [refreshProfiles, refreshToolchains]);

  useEffect(() => {
    const unsub = onHostStatusChange(({ reachable, message }) => {
      setHostReachable(reachable);
      setHostError(reachable ? null : message ?? HOST_UNREACHABLE_MESSAGE);
    });

    const handleOffline = () => {
      setHostReachable(false);
      setHostError(
        "You appear to be offline. Reconnect to your network or Tailscale to reach the 4Son host."
      );
    };
    const handleOnline = () => {
      void retryConnection();
    };
    const handleInstallPrompt = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e as BeforeInstallPromptEvent);
    };
    const handleAppInstalled = () => {
      setInstallPrompt(null);
    };

    window.addEventListener("offline", handleOffline);
    window.addEventListener("online", handleOnline);
    window.addEventListener("beforeinstallprompt", handleInstallPrompt);
    window.addEventListener("appinstalled", handleAppInstalled);
    return () => {
      unsub();
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("beforeinstallprompt", handleInstallPrompt);
      window.removeEventListener("appinstalled", handleAppInstalled);
    };
  }, [retryConnection]);

  const promptInstallApp = useCallback(async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    try {
      await installPrompt.userChoice;
    } finally {
      setInstallPrompt(null);
    }
  }, [installPrompt]);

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
        hostReachable,
        hostError,
        checkingHost,
        canInstallApp: installPrompt !== null,
        setTheme,
        toggleTheme,
        switchProfile,
        createProfile,
        updateActiveProfile,
        refreshProfiles,
        refreshToolchains,
        retryConnection,
        promptInstallApp,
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

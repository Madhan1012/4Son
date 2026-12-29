import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  BarChart3,
  Check,
  ChevronDown,
  Code2,
  Contrast,
  Cpu,
  Database,
  Download,
  Flame,
  GitBranch,
  GraduationCap,
  Moon,
  Network,
  RefreshCw,
  Search,
  Sun,
  Terminal,
  UserPlus,
} from "lucide-react";
import { useApp, type Theme } from "../context/AppContext";
import { LANGUAGE_META } from "../lib/api";
import type { Language } from "../types/api";
import { NewProfileModal } from "./NewProfileModal";
import { useToast } from "./Toast";

const LANGUAGES: Language[] = ["python", "c", "rust", "java"];

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return name.slice(0, 2).toUpperCase();
}

export function Navbar({ onOpenPalette }: { onOpenPalette?: () => void }) {
  const location = useLocation();
  const { notify } = useToast();
  const {
    profiles,
    activeProfile,
    toolchains,
    sqliteEngine,
    shellToolchains,
    theme,
    solvedToday,
    canInstallApp,
    setTheme,
    toggleTheme,
    switchProfile,
    refreshToolchains,
    promptInstallApp,
  } = useApp();

  const [tcOpen, setTcOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [refreshingTc, setRefreshingTc] = useState(false);

  const tcRef = useRef<HTMLDivElement>(null);
  const profRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (tcRef.current && !tcRef.current.contains(e.target as Node)) setTcOpen(false);
      if (profRef.current && !profRef.current.contains(e.target as Node)) setProfileOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const readyCount = toolchains
    ? LANGUAGES.filter((l) => toolchains[l]?.available).length
    : 0;
  const allReady = readyCount === 4;

  const isProblems =
    location.pathname === "/" || location.pathname.startsWith("/problems");
  const isSql = location.pathname.startsWith("/sql");
  const isBash = location.pathname.startsWith("/bash");
  const isGit = location.pathname.startsWith("/git");
  const isSystemDesign = location.pathname.startsWith("/system-design");
  const isStudy = location.pathname.startsWith("/study");
  const isProfile = location.pathname.startsWith("/profile");

  const handleRefreshTc = async () => {
    setRefreshingTc(true);
    await refreshToolchains(true);
    setRefreshingTc(false);
  };

  const navItems = [
    {
      to: "/problems",
      label: "DSA",
      shortLabel: "DSA",
      active: isProblems,
      color: "#ffa116",
      Icon: Code2,
    },
    {
      to: "/sql",
      label: "SQL",
      shortLabel: "SQL",
      active: isSql,
      color: "#38bdf8",
      Icon: Database,
    },
    {
      to: "/bash",
      label: "Bash",
      shortLabel: "Bash",
      active: isBash,
      color: "#22c55e",
      Icon: Terminal,
    },
    {
      to: "/git",
      label: "Git",
      shortLabel: "Git",
      active: isGit,
      color: "#f97316",
      Icon: GitBranch,
    },
    {
      to: "/system-design",
      label: "System Design",
      shortLabel: "SD",
      active: isSystemDesign,
      color: "#a855f7",
      Icon: Network,
    },
    {
      to: "/study",
      label: "Study",
      shortLabel: "Study",
      active: isStudy,
      color: "#14b8a6",
      Icon: GraduationCap,
    },
    {
      to: "/profile",
      label: "Profile / Tracker",
      shortLabel: "Profile",
      active: isProfile,
      color: "#ffa116",
      Icon: BarChart3,
    },
  ];

  const MobileThemeIcon = theme === "light" ? Sun : theme === "oled" ? Contrast : Moon;

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-[var(--border-default)] bg-[var(--bg-surface)]">
        {/* Primary Top Row (48px) */}
        <div className="mx-auto flex h-12 max-w-[1600px] items-center justify-between gap-2 px-2.5 sm:px-4">
          {/* Left: Logo + Desktop Nav Links */}
          <div className="flex min-w-0 items-center gap-4">
            <Link
              to="/problems"
              className="flex shrink-0 items-center gap-2 font-bold tracking-tight text-[var(--text-primary)]"
            >
              <span className="flex h-7 w-7 items-center justify-center rounded-md border border-[#ffa116]/35 bg-[#ffa116]/15">
                <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
                  <path
                    d="M4 16.5L10.5 5.5h3.2L7.8 15.5h7.2v2.8H4v-1.8zm10.5-11h4.8v12.8h-3V8.3h-1.8V5.5z"
                    fill="#ffa116"
                  />
                </svg>
              </span>
              <span className="text-[15px] font-bold">
                4<span className="text-[#ffa116]">Son</span>
              </span>
            </Link>

            <nav
              className="hidden h-12 items-center gap-0.5 md:flex"
              aria-label="Primary navigation"
            >
              {navItems.map(({ to, label, shortLabel, active, color, Icon }) => (
                <Link
                  key={to}
                  to={to}
                  className={`relative flex h-full items-center gap-1.5 px-2.5 text-[13px] font-medium transition-colors ${
                    active
                      ? "text-[var(--text-primary)]"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label !== shortLabel ? (
                    <>
                      <span className="hidden xl:inline">{label}</span>
                      <span className="xl:hidden">{shortLabel}</span>
                    </>
                  ) : (
                    <span>{label}</span>
                  )}
                  {active && (
                    <span
                      className="absolute right-2 bottom-0 left-2 h-[2px] rounded-full"
                      style={{ backgroundColor: color }}
                    />
                  )}
                </Link>
              ))}
            </nav>
          </div>

          {/* Right: Quick Search, Install, Streak, Toolchains, Theme, Profile Switcher */}
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {onOpenPalette && (
              <>
                <button
                  type="button"
                  onClick={onOpenPalette}
                  aria-label="Search problems"
                  title="Jump to problem"
                  className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] md:hidden"
                >
                  <Search className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={onOpenPalette}
                  aria-label="Open command palette (Ctrl+K)"
                  title="Quick jump to any problem or action (Ctrl+K)"
                  className="hidden cursor-pointer items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2.5 py-1.5 text-xs text-[var(--text-muted)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] md:flex"
                >
                  <Search className="h-3.5 w-3.5" />
                  <span>Jump...</span>
                  <kbd className="rounded bg-[var(--bg-surface)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-secondary)]">
                    Ctrl+K
                  </kbd>
                </button>
              </>
            )}

            {canInstallApp && (
              <button
                type="button"
                onClick={() => void promptInstallApp()}
                aria-label="Install 4Son app"
                title="Install 4Son as an app"
                className="flex h-8 cursor-pointer items-center gap-1 rounded-lg border border-[#ffa116]/40 bg-[#ffa116]/15 px-2 text-xs font-semibold text-[#ffa116] transition-colors hover:bg-[#ffa116]/25"
              >
                <Download className="h-3.5 w-3.5" />
                <span className="hidden lg:inline">Install</span>
              </button>
            )}

            {/* Daily Streak Pill */}
            <Link
              to="/profile"
              title={
                solvedToday
                  ? `Solved today! Current streak: ${activeProfile?.current_streak ?? 0}d (Longest: ${activeProfile?.longest_streak ?? 0}d)`
                  : `Solve a problem today to ${activeProfile?.current_streak ? "extend" : "start"} your streak (Longest: ${activeProfile?.longest_streak ?? 0}d)`
              }
              className={`flex h-8 items-center gap-1 rounded-full border px-2 text-xs font-semibold transition-colors sm:gap-1.5 sm:px-2.5 ${
                solvedToday
                  ? "border-[#ffa116]/45 bg-[#ffa116]/15 text-[#ffa116]"
                  : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Flame
                className={`h-3.5 w-3.5 ${
                  solvedToday ? "fill-[#ffa116] text-[#ffa116]" : "text-[var(--text-muted)]"
                }`}
              />
              <span>{activeProfile?.current_streak ?? 0}</span>
              <span className="hidden font-normal opacity-80 sm:inline">
                {(activeProfile?.current_streak ?? 0) === 1 ? "day" : "days"}
              </span>
            </Link>

            {/* Toolchain Status Popover */}
            <div className="relative" ref={tcRef}>
              <button
                type="button"
                onClick={() => setTcOpen((o) => !o)}
                aria-expanded={tcOpen}
                aria-label="Local compiler toolchains status"
                className="flex h-8 cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-2 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)] sm:px-2.5"
              >
                <Cpu className="h-3.5 w-3.5" />
                <span
                  className={`h-2 w-2 rounded-full ${
                    !toolchains
                      ? "bg-zinc-500"
                      : allReady
                      ? "bg-[#2cbb5d]"
                      : "bg-[#ffc01e]"
                  }`}
                />
                <span className="hidden font-mono text-[11px] md:inline">
                  {toolchains ? `${readyCount}/4` : "..."}
                </span>
              </button>

              {tcOpen && (
                <div className="fixed top-14 right-2 left-2 z-50 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-3 shadow-xl sm:absolute sm:top-auto sm:right-0 sm:left-auto sm:mt-2 sm:w-80">
                  <div className="mb-2.5 flex items-center justify-between border-b border-[var(--border-default)] pb-2">
                    <span className="text-xs font-semibold text-[var(--text-primary)]">
                      Local Judge Toolchains
                    </span>
                    <button
                      type="button"
                      onClick={handleRefreshTc}
                      className="flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                    >
                      <RefreshCw className={`h-3 w-3 ${refreshingTc ? "animate-spin" : ""}`} />
                      Refresh
                    </button>
                  </div>
                  <div className="space-y-2">
                    {LANGUAGES.map((lang) => {
                      const info = toolchains?.[lang];
                      return (
                        <div
                          key={lang}
                          className="flex items-start justify-between gap-2 rounded-lg bg-[var(--bg-subtle)] px-2.5 py-2"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span
                                className={`h-2 w-2 shrink-0 rounded-full ${
                                  info?.available ? "bg-[#2cbb5d]" : "bg-[#ff375f]"
                                }`}
                              />
                              <span className="text-xs font-semibold">
                                {info?.label ?? LANGUAGE_META[lang].label}
                              </span>
                            </div>
                            <p className="mt-0.5 truncate pl-3.5 font-mono text-[11px] text-[var(--text-muted)]">
                              {info?.available
                                ? info.version
                                : `Missing: ${info?.command ?? lang}`}
                            </p>
                          </div>
                          <span
                            className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                              info?.available
                                ? "bg-[#2cbb5d]/15 text-[var(--accept)]"
                                : "bg-[#ff375f]/15 text-[var(--hard)]"
                            }`}
                          >
                            {info?.available ? "Ready" : "Unavailable"}
                          </span>
                        </div>
                      );
                    })}
                    {sqliteEngine && (
                      <div className="flex items-start justify-between gap-2 rounded-lg border border-[#38bdf8]/20 bg-[var(--bg-subtle)] px-2.5 py-2">
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <span className="h-2 w-2 shrink-0 rounded-full bg-[#38bdf8]" />
                            <span className="text-xs font-semibold">SQL Engine</span>
                          </div>
                          <p className="mt-0.5 truncate pl-3.5 font-mono text-[11px] text-[var(--text-muted)]">
                            {sqliteEngine.version} (in-memory)
                          </p>
                        </div>
                        <span className="shrink-0 rounded bg-[#38bdf8]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#38bdf8]">
                          Ready
                        </span>
                      </div>
                    )}
                    {shellToolchains && (
                      <div className="rounded-lg border border-[#22c55e]/20 bg-[var(--bg-subtle)] px-2.5 py-2">
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <span
                              className={`h-2 w-2 shrink-0 rounded-full ${
                                shellToolchains.bash.available &&
                                shellToolchains.git.available
                                  ? "bg-[#22c55e]"
                                  : "bg-[#ffc01e]"
                              }`}
                            />
                            <span className="text-xs font-semibold">
                              Bash / Git Sandbox
                            </span>
                          </div>
                          <span className="shrink-0 rounded bg-[#22c55e]/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#22c55e]">
                            {shellToolchains.sandbox_mode === "bubblewrap"
                              ? "bwrap"
                              : "rlimit"}
                          </span>
                        </div>
                        <p className="mt-1 truncate pl-3.5 font-mono text-[10.5px] text-[var(--text-muted)]">
                          bash {shellToolchains.bash.available ? "✓" : "✗"} · git{" "}
                          {shellToolchains.git.available ? "✓" : "✗"} · awk{" "}
                          {shellToolchains.awk.available ? "✓" : "✗"} · sed{" "}
                          {shellToolchains.sed.available ? "✓" : "✗"} · grep{" "}
                          {shellToolchains.grep.available ? "✓" : "✗"}
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Compact single-tap Theme toggle on <sm */}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch theme (current: ${theme})`}
              title={`Switch theme (current: ${theme})`}
              className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] sm:hidden"
            >
              <MobileThemeIcon className="h-3.5 w-3.5" aria-hidden="true" />
            </button>

            {/* Desktop 3-way Theme Switcher */}
            <div
              role="radiogroup"
              aria-label="Color theme"
              className="hidden h-8 items-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] p-0.5 sm:flex"
            >
              {(
                [
                  { id: "light", label: "Light theme", short: "Light", Icon: Sun },
                  { id: "dark", label: "Dark theme", short: "Dark", Icon: Moon },
                  { id: "oled", label: "OLED true black theme", short: "OLED", Icon: Contrast },
                ] as { id: Theme; label: string; short: string; Icon: typeof Sun }[]
              ).map(({ id, label, short, Icon }) => {
                const active = theme === id;
                return (
                  <button
                    key={id}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    aria-label={label}
                    title={label}
                    onClick={() => setTheme(id)}
                    className={`flex h-full cursor-pointer items-center justify-center rounded-md px-1.5 transition-colors ${
                      active
                        ? id === "oled"
                          ? "bg-black text-[#ffa116] ring-1 ring-[#3f3f46]"
                          : "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] shadow-sm"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    <span className="sr-only">{short}</span>
                  </button>
                );
              })}
            </div>

            {/* Local Profile Switcher */}
            <div className="relative" ref={profRef}>
              <button
                type="button"
                onClick={() => setProfileOpen((o) => !o)}
                aria-expanded={profileOpen}
                aria-label="Switch local profile"
                className="flex h-8 cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] py-1 pr-1.5 pl-1 text-xs font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-surface-hover)] sm:gap-2 sm:pr-2 sm:pl-1.5"
              >
                <span
                  className="flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-bold text-[#1a1a1a]"
                  style={{ backgroundColor: activeProfile?.avatar_color ?? "#ffa116" }}
                >
                  {initials(activeProfile?.display_name ?? "LC")}
                </span>
                <span className="hidden max-w-[110px] truncate sm:inline">
                  {activeProfile?.display_name ?? "Local Coder"}
                </span>
                <ChevronDown className="h-3.5 w-3.5 text-[var(--text-muted)]" />
              </button>

              {profileOpen && (
                <div className="fixed top-14 right-2 left-2 z-50 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-2 shadow-xl sm:absolute sm:top-auto sm:right-0 sm:left-auto sm:mt-2 sm:w-64">
                  <div className="px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                    Local Profiles (Offline)
                  </div>
                  <div className="max-h-60 space-y-1 overflow-y-auto">
                    {profiles.map((p) => {
                      const active = p.id === activeProfile?.id;
                      return (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() => {
                            switchProfile(p.id);
                            setProfileOpen(false);
                            notify(`Switched profile to ${p.display_name}`, "info");
                          }}
                          className={`flex w-full cursor-pointer items-center justify-between rounded-lg px-2 py-2 text-left text-xs transition-colors ${
                            active
                              ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
                              : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                          }`}
                        >
                          <div className="flex min-w-0 items-center gap-2.5">
                            <span
                              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[10px] font-bold text-[#1a1a1a]"
                              style={{ backgroundColor: p.avatar_color }}
                            >
                              {initials(p.display_name)}
                            </span>
                            <div className="min-w-0">
                              <div className="truncate font-medium text-[var(--text-primary)]">
                                {p.display_name}
                              </div>
                              <div className="truncate text-[10px] text-[var(--text-muted)]">
                                @{p.username} · {LANGUAGE_META[p.preferred_lang].label}
                              </div>
                            </div>
                          </div>
                          {active && <Check className="h-3.5 w-3.5 shrink-0 text-[#ffa116]" />}
                        </button>
                      );
                    })}
                  </div>
                  <div className="mt-2 border-t border-[var(--border-default)] pt-2">
                    <button
                      type="button"
                      onClick={() => {
                        setProfileOpen(false);
                        setModalOpen(true);
                      }}
                      className="flex w-full cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-[var(--accent-text)] transition-colors hover:bg-[#ffa116]/10"
                    >
                      <UserPlus className="h-3.5 w-3.5" />
                      <span>+ New Local Profile</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Mobile Track Navigation Strip (36px, fits 380px cleanly with zero overflow) */}
        <nav
          className="grid h-9 grid-cols-7 border-t border-[var(--border-default)] bg-[var(--bg-subtle)]/75 md:hidden"
          aria-label="Mobile track navigation"
        >
          {navItems.map(({ to, shortLabel, active, color, Icon }) => (
            <Link
              key={to}
              to={to}
              className={`relative flex flex-col items-center justify-center gap-0.5 text-[10px] font-semibold transition-colors ${
                active
                  ? "text-[var(--text-primary)]"
                  : "text-[var(--text-secondary)]"
              }`}
            >
              <Icon className="h-3.5 w-3.5" style={active ? { color } : undefined} />
              <span className="leading-none">{shortLabel}</span>
              {active && (
                <span
                  className="absolute right-1.5 bottom-0 left-1.5 h-[2px] rounded-full"
                  style={{ backgroundColor: color }}
                />
              )}
            </Link>
          ))}
        </nav>
      </header>

      <NewProfileModal open={modalOpen} onClose={() => setModalOpen(false)} />
    </>
  );
}

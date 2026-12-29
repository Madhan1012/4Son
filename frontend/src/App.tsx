import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Loader2, RefreshCw, WifiOff } from "lucide-react";
import { useApp } from "./context/AppContext";
import { Navbar } from "./components/Navbar";
import { HostStatusBanner } from "./components/HostStatusBanner";
import { CommandPalette } from "./components/CommandPalette";

const ProblemListPage = lazy(() =>
  import("./pages/ProblemListPage").then((m) => ({ default: m.ProblemListPage }))
);
const ProblemWorkspacePage = lazy(() =>
  import("./pages/ProblemWorkspacePage").then((m) => ({ default: m.ProblemWorkspacePage }))
);
const SqlListPage = lazy(() =>
  import("./pages/SqlListPage").then((m) => ({ default: m.SqlListPage }))
);
const SqlWorkspacePage = lazy(() =>
  import("./pages/SqlWorkspacePage").then((m) => ({ default: m.SqlWorkspacePage }))
);
const SystemDesignListPage = lazy(() =>
  import("./pages/SystemDesignListPage").then((m) => ({
    default: m.SystemDesignListPage,
  }))
);
const SystemDesignWorkspacePage = lazy(() =>
  import("./pages/SystemDesignWorkspacePage").then((m) => ({
    default: m.SystemDesignWorkspacePage,
  }))
);
const ShellListPage = lazy(() =>
  import("./pages/ShellListPage").then((m) => ({ default: m.ShellListPage }))
);
const ShellWorkspacePage = lazy(() =>
  import("./pages/ShellWorkspacePage").then((m) => ({
    default: m.ShellWorkspacePage,
  }))
);
const ProfileDashboardPage = lazy(() =>
  import("./pages/ProfileDashboardPage").then((m) => ({ default: m.ProfileDashboardPage }))
);
const StudyHubPage = lazy(() =>
  import("./pages/StudyHubPage").then((m) => ({ default: m.StudyHubPage }))
);
const MockTestPage = lazy(() =>
  import("./pages/MockTestPage").then((m) => ({ default: m.MockTestPage }))
);

function PageFallback() {
  return (
    <div className="flex h-[calc(100vh-48px)] items-center justify-center gap-2 text-xs text-[var(--text-muted)]">
      <Loader2 className="h-4 w-4 animate-spin text-[#ffa116]" />
      <span>Loading...</span>
    </div>
  );
}

export default function App() {
  const [paletteOpen, setPaletteOpen] = useState(false);
  const { activeProfile, loadingProfiles, hostReachable, hostError, checkingHost, retryConnection } =
    useApp();

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, []);

  const showOfflineEmptyState = !loadingProfiles && !activeProfile && !hostReachable;

  return (
    <div className="min-h-dvh bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <Navbar onOpenPalette={() => setPaletteOpen(true)} />
      <HostStatusBanner />
      {showOfflineEmptyState ? (
        <main className="mx-auto flex max-w-md flex-col items-center px-4 py-16 text-center">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-[var(--hard)]/35 bg-[var(--hard)]/12 text-[var(--hard)]">
            <WifiOff className="h-6 w-6" />
          </div>
          <h1 className="text-base font-bold text-[var(--text-primary)]">
            4Son Host Unreachable
          </h1>
          <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
            {hostError ??
              "Could not connect to your 4Son backend. Make sure your Linux host is awake, Tailscale is connected, and make serve-tailnet is running."}
          </p>
          <button
            type="button"
            onClick={() => void retryConnection()}
            disabled={checkingHost}
            className="mt-5 inline-flex cursor-pointer items-center gap-2 rounded-lg bg-[#ffa116] px-4 py-2 text-xs font-semibold text-[#1a1a1a] transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${checkingHost ? "animate-spin" : ""}`} />
            <span>{checkingHost ? "Reconnecting..." : "Retry Connection"}</span>
          </button>
        </main>
      ) : (
        <Suspense fallback={<PageFallback />}>
          <Routes>
            <Route path="/" element={<Navigate to="/problems" replace />} />
            <Route path="/problems" element={<ProblemListPage />} />
            <Route path="/problems/:slug" element={<ProblemWorkspacePage />} />
            <Route path="/sql" element={<SqlListPage />} />
            <Route path="/sql/:slug" element={<SqlWorkspacePage />} />
            <Route path="/bash" element={<ShellListPage track="bash" />} />
            <Route path="/bash/:slug" element={<ShellWorkspacePage track="bash" />} />
            <Route path="/git" element={<ShellListPage track="git" />} />
            <Route path="/git/:slug" element={<ShellWorkspacePage track="git" />} />
            <Route path="/system-design" element={<SystemDesignListPage />} />
            <Route path="/system-design/:slug" element={<SystemDesignWorkspacePage />} />
            <Route path="/study" element={<StudyHubPage />} />
            <Route path="/study/mock/:sessionId" element={<MockTestPage />} />
            <Route path="/profile" element={<ProfileDashboardPage />} />
            <Route path="*" element={<Navigate to="/problems" replace />} />
          </Routes>
        </Suspense>
      )}
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  );
}

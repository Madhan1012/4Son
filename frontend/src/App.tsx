import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { Navbar } from "./components/Navbar";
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
const ProfileDashboardPage = lazy(() =>
  import("./pages/ProfileDashboardPage").then((m) => ({ default: m.ProfileDashboardPage }))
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

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <Navbar onOpenPalette={() => setPaletteOpen(true)} />
      <Suspense fallback={<PageFallback />}>
        <Routes>
          <Route path="/" element={<Navigate to="/problems" replace />} />
          <Route path="/problems" element={<ProblemListPage />} />
          <Route path="/problems/:slug" element={<ProblemWorkspacePage />} />
          <Route path="/sql" element={<SqlListPage />} />
          <Route path="/sql/:slug" element={<SqlWorkspacePage />} />
          <Route path="/profile" element={<ProfileDashboardPage />} />
          <Route path="*" element={<Navigate to="/problems" replace />} />
        </Routes>
      </Suspense>
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  );
}

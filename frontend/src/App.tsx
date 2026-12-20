import { Navigate, Route, Routes } from "react-router-dom";
import { Navbar } from "./components/Navbar";
import { ProblemListPage } from "./pages/ProblemListPage";
import { ProblemWorkspacePage } from "./pages/ProblemWorkspacePage";
import { ProfileDashboardPage } from "./pages/ProfileDashboardPage";

export default function App() {
  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <Navbar />
      <Routes>
        <Route path="/" element={<Navigate to="/problems" replace />} />
        <Route path="/problems" element={<ProblemListPage />} />
        <Route path="/problems/:slug" element={<ProblemWorkspacePage />} />
        <Route path="/profile" element={<ProfileDashboardPage />} />
        <Route path="*" element={<Navigate to="/problems" replace />} />
      </Routes>
    </div>
  );
}

import React, { useState } from "react";
import { X, UserPlus } from "lucide-react";
import { useApp } from "../context/AppContext";
import { LANGUAGE_META } from "../lib/api";
import type { Language } from "../types/api";

const AVATAR_COLORS = [
  "#ffa116",
  "#00b8a3",
  "#3b82f6",
  "#a855f7",
  "#ff375f",
  "#22c55e",
  "#eab308",
  "#ec4899",
];

const LANGUAGES: Language[] = ["python", "c", "rust", "java"];

export function NewProfileModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { createProfile } = useApp();
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [avatarColor, setAvatarColor] = useState(AVATAR_COLORS[0]);
  const [preferredLang, setPreferredLang] = useState<Language>("python");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const cleanUser = username.trim();
    const cleanName = displayName.trim() || cleanUser;
    if (!/^[a-zA-Z0-9_-]{1,40}$/.test(cleanUser)) {
      setError("Username may only contain letters, numbers, underscores, and hyphens.");
      return;
    }
    setSubmitting(true);
    try {
      await createProfile({
        username: cleanUser,
        display_name: cleanName,
        avatar_color: avatarColor,
        preferred_lang: preferredLang,
      });
      setUsername("");
      setDisplayName("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create profile.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-profile-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <UserPlus className="h-5 w-5 text-[var(--accent)]" />
            <h2 id="new-profile-title" className="text-base font-semibold">
              New Local Profile
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="cursor-pointer rounded-md p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mb-4 text-xs text-[var(--text-secondary)]">
          100% offline SQLite profile — no password or login required. Each profile tracks its own
          submissions, drafts, notes, bookmarks, and daily streak.
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="profile-username" className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
              Username
            </label>
            <input
              id="profile-username"
              type="text"
              required
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. rust_grinder"
              className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="profile-display-name" className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
              Display Name
            </label>
            <input
              id="profile-display-name"
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="e.g. Alex Chen"
              className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
            />
          </div>

          <div>
            <span className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]">
              Default Language
            </span>
            <div className="grid grid-cols-4 gap-2">
              {LANGUAGES.map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => setPreferredLang(lang)}
                  className={`cursor-pointer rounded-lg border px-2 py-1.5 text-xs font-medium transition-colors ${
                    preferredLang === lang
                      ? "border-[var(--accent)] bg-[var(--accent)]/15 text-[var(--accent-text)]"
                      : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
                  }`}
                >
                  {LANGUAGE_META[lang].label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <span className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]">
              Avatar Color
            </span>
            <div className="flex items-center gap-2">
              {AVATAR_COLORS.map((color) => (
                <button
                  key={color}
                  type="button"
                  onClick={() => setAvatarColor(color)}
                  aria-label={`Select color ${color}`}
                  className={`h-7 w-7 cursor-pointer rounded-full transition-transform ${
                    avatarColor === color
                      ? "scale-110 ring-2 ring-white ring-offset-2 ring-offset-[var(--bg-surface)]"
                      : "opacity-80 hover:opacity-100"
                  }`}
                  style={{ backgroundColor: color }}
                />
              ))}
            </div>
          </div>

          {error && (
            <p className="rounded-lg border border-[var(--hard)]/40 bg-[var(--hard)]/10 px-3 py-2 text-xs text-[var(--hard)]">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="cursor-pointer rounded-lg border border-[var(--border-default)] px-3.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="cursor-pointer rounded-lg bg-[#ffa116] px-4 py-1.5 text-xs font-semibold text-[#1a1a1a] transition-opacity hover:opacity-90 disabled:opacity-50"
            >
              {submitting ? "Creating..." : "Create Profile"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

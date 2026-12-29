import { RefreshCw, WifiOff } from "lucide-react";
import { useApp } from "../context/AppContext";

export function HostStatusBanner() {
  const { hostReachable, hostError, checkingHost, retryConnection } = useApp();

  if (hostReachable) return null;

  return (
    <div
      role="alert"
      aria-live="assertive"
      className="border-b border-[var(--hard)]/40 bg-[var(--hard)]/15 px-3 py-2.5 text-xs text-[var(--text-primary)]"
    >
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-start gap-2">
          <WifiOff className="mt-0.5 h-4 w-4 shrink-0 text-[var(--hard)]" />
          <div className="min-w-0">
            <p className="font-semibold text-[var(--hard)]">4Son host is unreachable</p>
            <p className="mt-0.5 text-[11px] leading-snug text-[var(--text-secondary)]">
              {hostError ??
                "Check that your Linux host is awake, Tailscale is connected, and make serve-tailnet is running."}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void retryConnection()}
          disabled={checkingHost}
          className="flex shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--hard)]/40 bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-surface-hover)] disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${checkingHost ? "animate-spin" : ""}`} />
          <span>{checkingHost ? "Checking..." : "Retry"}</span>
        </button>
      </div>
    </div>
  );
}

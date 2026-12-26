import { useState, type FormEvent, type ReactNode } from "react";
import axios from "axios";
import { Activity, ArrowRight, LockKeyhole, LogOut } from "lucide-react";
import { api, clearApiKey, setApiKey } from "../lib/api";

interface AuthGateProps {
  children: ReactNode;
}

export default function AuthGate({ children }: AuthGateProps) {
  const [key, setKey] = useState("");
  const [authenticated, setAuthenticated] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedKey = key.trim();

    if (!trimmedKey) {
      setError("Please enter your API key.");
      return;
    }

    setLoading(true);
    setError("");

    setApiKey(trimmedKey);

    try {
      // This protected endpoint requires incidents:read.
      await api.get("/incidents", {
        params: { limit: 1 },
      });

      setAuthenticated(true);
      setKey("");
    } catch (err) {
      clearApiKey();

      if (axios.isAxiosError(err)) {
        const status = err.response?.status;
        const detail = err.response?.data?.detail;

        if (status === 401) {
          setError("Invalid, expired or revoked API key.");
        } else if (status === 403) {
          setError(
            typeof detail === "string"
              ? detail
              : "Access denied. Check your API key permissions and organization status.",
          );
        } else if (!err.response) {
          setError("Cannot reach the TraceWise backend.");
        } else {
          setError(
            typeof detail === "string"
              ? detail
              : "Authentication request failed.",
          );
        }
      } else {
        setError("An unexpected error occurred.");
      }
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    clearApiKey();
    setAuthenticated(false);
    setError("");
  }

  if (authenticated) {
    return (
      <div className="min-h-screen">
        <div className="flex items-center justify-between border-b border-slate-800 bg-[#0d1525] px-5 py-2">
          <span className="flex items-center gap-2 text-xs text-emerald-400">
            <Activity size={14} />
            Authenticated API session
          </span>

          <button
            onClick={handleLogout}
            className="flex items-center gap-2 text-xs text-slate-400 transition hover:text-white"
          >
            <LogOut size={14} />
            Disconnect
          </button>
        </div>

        {children}
      </div>
    );
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0b1120] px-5 py-10">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-[#111c2e] p-8 shadow-2xl">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-cyan-400/10 text-cyan-400">
            <Activity size={28} />
          </div>

          <h1 className="text-2xl font-bold text-white">TraceWise</h1>

          <p className="mt-2 text-sm text-slate-400">
            Cloud Reliability & Root-Cause Intelligence
          </p>
        </div>

        <div className="mb-6">
          <h2 className="text-lg font-semibold text-white">
            Connect your workspace
          </h2>

          <p className="mt-2 text-sm leading-6 text-slate-400">
            Enter an existing TraceWise API key to access your organization's
            monitoring data.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <label className="block">
            <span className="mb-2 block text-sm text-slate-300">
              TraceWise API key
            </span>

            <div className="flex items-center gap-3 rounded-lg border border-slate-700 bg-[#0b1120] px-3 focus-within:border-cyan-400">
              <LockKeyhole size={17} className="shrink-0 text-slate-500" />

              <input
                type="password"
                autoComplete="off"
                spellCheck={false}
                value={key}
                onChange={(event) => setKey(event.target.value)}
                placeholder="tw_live_..."
                className="w-full bg-transparent py-3 text-sm text-white outline-none placeholder:text-slate-600"
              />
            </div>
          </label>

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-400"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading || !key.trim()}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-400 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-300 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Verifying API key..." : "Connect to TraceWise"}
            {!loading && <ArrowRight size={17} />}
          </button>
        </form>

        <div className="mt-6 rounded-lg border border-slate-800 bg-slate-900/50 p-3">
          <p className="text-xs leading-5 text-slate-500">
            Your API key is kept in memory only. It is not saved in browser
            storage. This dashboard requires the incidents:read permission.
          </p>
        </div>
      </div>
    </main>
  );
}

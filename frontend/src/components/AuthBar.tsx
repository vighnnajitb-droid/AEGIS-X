import { useState } from "react";
import { LogOut, ShieldCheck, UserPlus } from "lucide-react";
import { apiClient, getStoredSession, setStoredSession } from "../services/api";
import type { AuthSession } from "../types/api";

interface AuthBarProps {
  onAuthChange?: (session: AuthSession | null) => void;
}

export function AuthBar({ onAuthChange }: AuthBarProps) {
  const [session, setSession] = useState<AuthSession | null>(getStoredSession);
  const [showForm, setShowForm] = useState(false);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result =
        mode === "register"
          ? await apiClient.register({
              email,
              full_name: fullName,
              password,
              role: "analyst",
            })
          : await apiClient.login({ email, password });
      setStoredSession(result);
      setSession(result);
      setShowForm(false);
      setPassword("");
      onAuthChange?.(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setBusy(false);
    }
  }

  function handleLogout() {
    setStoredSession(null);
    setSession(null);
    onAuthChange?.(null);
  }

  if (session) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2 text-xs font-mono">
        <span className="flex items-center gap-2 text-emerald-300">
          <ShieldCheck className="h-4 w-4" />
          Signed in: {session.full_name} ({session.role}) — {session.email}
        </span>
        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex items-center gap-1 rounded border border-slate-700 bg-obsidian-900 px-2.5 py-1 text-slate-300 hover:bg-slate-800"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign out
        </button>
      </div>
    );
  }

  return (
    <div className="rounded border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-amber-200">
          Upload, import, and case mutations require an authenticated investigator JWT (RBAC).
        </span>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/10 px-3 py-1 font-mono text-emerald-300 hover:bg-emerald-500/20"
        >
          <UserPlus className="h-3.5 w-3.5" />
          {showForm ? "Close" : "Sign In / Register"}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="mt-3 grid grid-cols-1 gap-2.5 border-t border-slate-800 pt-3 md:grid-cols-4">
          <div className="flex gap-2 md:col-span-4 font-mono">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`rounded px-2.5 py-1 ${
                mode === "login"
                  ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                  : "bg-obsidian-900 text-slate-400 border border-slate-800"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`rounded px-2.5 py-1 ${
                mode === "register"
                  ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                  : "bg-obsidian-900 text-slate-400 border border-slate-800"
              }`}
            >
              Register Analyst
            </button>
          </div>
          {mode === "register" && (
            <input
              type="text"
              required
              placeholder="Full Name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="rounded border border-slate-700 bg-obsidian-950 px-2.5 py-1.5 text-slate-200 focus:border-emerald-500 focus:outline-none"
            />
          )}
          <input
            type="email"
            required
            placeholder="investigator@agency.local"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="rounded border border-slate-700 bg-obsidian-950 px-2.5 py-1.5 text-slate-200 focus:border-emerald-500 focus:outline-none"
          />
          <input
            type="password"
            required
            minLength={mode === "register" ? 8 : 1}
            placeholder={mode === "register" ? "Password (min 8 chars)" : "Password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="rounded border border-slate-700 bg-obsidian-950 px-2.5 py-1.5 text-slate-200 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy}
            className="rounded border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 font-mono text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
          >
            {busy ? "Authenticating..." : mode === "register" ? "Create Account" : "Sign In"}
          </button>
          {error && (
            <div className="md:col-span-4 font-mono text-amber-300">{error}</div>
          )}
        </form>
      )}
    </div>
  );
}

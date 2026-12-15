"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ErrorNote } from "@/components/ui";
import { homeFor, login } from "@/lib/api";

const DEMO_USERS = [
  { username: "admin", password: "admin12345", role: "Admin: runs the end-of-day batch" },
  { username: "teller", password: "teller12345", role: "Teller: enters transactions" },
  { username: "juan", password: "juan12345", role: "Customer: Juan Dela Cruz" },
];

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!username || !password) {
      setError("Enter your username and password.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const me = await login(username, password);
      router.replace(homeFor(me.role));
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-sm">
        <h1 className="text-2xl font-semibold">LedgerLite</h1>
        <p className="mt-1 text-sm text-slate-500">Mini core banking with a COBOL batch engine</p>

        <form onSubmit={submit} className="mt-6 space-y-4 rounded-xl border border-slate-200 bg-white p-6">
          <label className="block text-sm">
            <span className="text-slate-700">Username</span>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              autoFocus
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 outline-none focus:border-slate-500"
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-700">Password</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 outline-none focus:border-slate-500"
            />
          </label>
          <ErrorNote message={error} />
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60"
          >
            {busy ? "Logging in…" : "Log in"}
          </button>
        </form>

        <div className="mt-6 text-sm">
          <p className="mb-2 text-slate-500">Demo accounts (from seed_demo). Click one to fill it in:</p>
          <ul className="space-y-1">
            {DEMO_USERS.map((u) => (
              <li key={u.username}>
                <button
                  type="button"
                  onClick={() => {
                    setUsername(u.username);
                    setPassword(u.password);
                    setError("");
                  }}
                  className="text-left text-slate-700 hover:underline"
                >
                  <span className="font-mono">{u.username}</span> <span className="text-slate-400">· {u.role}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </main>
  );
}

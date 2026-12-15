"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api, ApiError, clearToken, getToken, homeFor, type Me, type Role } from "@/lib/api";

const NAV: { href: string; label: string; roles: Role[] }[] = [
  { href: "/dashboard", label: "Accounts", roles: ["customer", "teller", "admin"] },
  { href: "/teller", label: "Teller", roles: ["teller", "admin"] },
  { href: "/batch", label: "End of day", roles: ["admin"] },
];

/**
 * Wraps every logged-in page: checks the token, loads who the user is,
 * sends them away if their role isn't allowed here, and draws the top bar.
 */
export default function AppShell({
  allow,
  children,
}: {
  allow: Role[];
  children: (me: Me) => React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    api<Me>("/api/me/")
      .then((user) => {
        if (!allow.includes(user.role)) router.replace(homeFor(user.role));
        else setMe(user);
      })
      .catch((err: ApiError) => {
        if (err.status === 401) router.replace("/login");
        else setError(err.message);
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function logout() {
    clearToken();
    router.replace("/login");
  }

  if (error) {
    return (
      <main className="mx-auto max-w-xl p-8">
        <p className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</p>
      </main>
    );
  }
  if (!me) {
    return <main className="p-8 text-sm text-slate-500">Loading…</main>;
  }

  return (
    <div className="min-h-full">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center gap-6 px-6 py-3">
          <Link href={homeFor(me.role)} className="font-semibold text-slate-900">
            LedgerLite
          </Link>
          <nav className="flex gap-1 text-sm">
            {NAV.filter((n) => n.roles.includes(me.role)).map((n) => (
              <Link
                key={n.href}
                href={n.href}
                className={`rounded-md px-3 py-1.5 ${
                  pathname === n.href ? "bg-slate-100 font-medium text-slate-900" : "text-slate-600 hover:bg-slate-50"
                }`}
              >
                {n.label}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <span className="text-slate-600">
              {me.full_name || me.username}
              {me.role !== me.username && <span className="text-slate-400"> · {me.role}</span>}
            </span>
            <button onClick={logout} className="rounded-md border border-slate-300 px-3 py-1.5 hover:bg-slate-50">
              Log out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-6 py-8">{children(me)}</main>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { Card, Empty, ErrorNote, StatusBadge, td, th } from "@/components/ui";
import { api, type Account, type Me, type Transaction } from "@/lib/api";
import { money, when } from "@/lib/format";

export default function DashboardPage() {
  return <AppShell allow={["customer", "teller", "admin"]}>{(me) => <Dashboard me={me} />}</AppShell>;
}

function Dashboard({ me }: { me: Me }) {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [txns, setTxns] = useState<Transaction[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    // Customers only get their own rows back; the API enforces that.
    Promise.all([api<Account[]>("/api/accounts/"), api<Transaction[]>("/api/transactions/")])
      .then(([a, t]) => {
        setAccounts(a);
        setTxns(t);
      })
      .catch((err) => setError(err.message));
  }, []);

  const pending = txns.filter((t) => t.status === "PENDING").length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">{me.role === "customer" ? `Hello, ${me.full_name}` : "All accounts"}</h1>
        <p className="text-sm text-slate-500">
          Balances update after the end-of-day COBOL batch posts your transactions.
          {pending > 0 && ` ${pending} transaction${pending > 1 ? "s are" : " is"} waiting for tonight's batch.`}
        </p>
      </div>

      <ErrorNote message={error} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {accounts?.map((a) => (
          <div key={a.acct_id} className="rounded-xl border border-slate-200 bg-white p-5">
            <p className="font-mono text-xs text-slate-500">{a.acct_id}</p>
            <p className="text-sm text-slate-700">{a.customer_name}</p>
            <p className="mt-3 text-2xl font-semibold">{money(a.balance)}</p>
            <p className="text-xs text-slate-400">Posted balance</p>
          </div>
        ))}
        {accounts?.length === 0 && <Empty>No accounts yet.</Empty>}
        {!accounts && !error && <p className="text-sm text-slate-500">Loading…</p>}
      </div>

      <Card title="Transaction history">
        {txns.length === 0 ? (
          <Empty>No transactions yet.</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className={th}>Date</th>
                  <th className={th}>Account</th>
                  <th className={th}>Type</th>
                  <th className={`${th} text-right`}>Amount</th>
                  <th className={th}>Status</th>
                </tr>
              </thead>
              <tbody>
                {txns.map((t) => (
                  <tr key={t.id}>
                    <td className={td}>{when(t.created_at)}</td>
                    <td className={`${td} font-mono text-xs`}>{t.account}</td>
                    <td className={td}>{t.type_display}</td>
                    <td className={`${td} text-right ${t.type === "W" ? "text-red-700" : "text-emerald-700"}`}>
                      {t.type === "W" ? "−" : "+"}
                      {money(t.amount)}
                    </td>
                    <td className={td}>
                      <StatusBadge status={t.status} />
                      {t.reason && <span className="ml-2 text-xs text-slate-500">{t.reason.toLowerCase()}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { Card, Empty, ErrorNote, StatusBadge, td, th } from "@/components/ui";
import { api, type Account, type Transaction } from "@/lib/api";
import { money, when } from "@/lib/format";

const MAX_AMOUNT = 9_999_999.99; // COBOL field TI-AMOUNT is PIC 9(7)V99

export default function TellerPage() {
  return <AppShell allow={["teller", "admin"]}>{() => <Teller />}</AppShell>;
}

function Teller() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [pending, setPending] = useState<Transaction[]>([]);
  const [loadError, setLoadError] = useState("");

  const [account, setAccount] = useState("");
  const [type, setType] = useState<"D" | "W">("D");
  const [amount, setAmount] = useState("");
  const [formError, setFormError] = useState("");
  const [saved, setSaved] = useState("");
  const [busy, setBusy] = useState(false);

  const loadPending = useCallback(() => {
    api<Transaction[]>("/api/transactions/?status=PENDING")
      .then(setPending)
      .catch((err) => setLoadError(err.message));
  }, []);

  useEffect(() => {
    api<Account[]>("/api/accounts/")
      .then((a) => {
        setAccounts(a);
        if (a.length) setAccount(a[0].acct_id);
      })
      .catch((err) => setLoadError(err.message));
    loadPending();
  }, [loadPending]);

  // Same rules the COBOL record and Django model enforce, checked early.
  function validate(): string {
    if (!account) return "Choose an account.";
    if (!amount.trim()) return "Enter an amount.";
    if (!/^\d+(\.\d{1,2})?$/.test(amount.trim())) return "Use a number with up to 2 decimals, like 1500 or 1500.50.";
    const value = Number(amount);
    if (value <= 0) return "The amount must be more than zero.";
    if (value > MAX_AMOUNT) return `The most one transaction can be is ${money(MAX_AMOUNT)}.`;
    return "";
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const problem = validate();
    setFormError(problem);
    setSaved("");
    if (problem) return;

    setBusy(true);
    try {
      const txn = await api<Transaction>("/api/transactions/", {
        method: "POST",
        body: JSON.stringify({ account, type, amount: amount.trim() }),
      });
      setSaved(`${txn.type_display} of ${money(txn.amount)} to ${txn.account} saved as pending.`);
      setAmount("");
      loadPending();
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Teller</h1>
        <p className="text-sm text-slate-500">
          New transactions wait as pending. Balances change only when the end-of-day batch runs.
        </p>
      </div>

      <ErrorNote message={loadError} />

      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <Card title="New transaction">
          <form onSubmit={submit} className="space-y-4">
            <label className="block text-sm">
              <span className="text-slate-700">Account</span>
              <select
                value={account}
                onChange={(e) => setAccount(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2"
              >
                {accounts.map((a) => (
                  <option key={a.acct_id} value={a.acct_id}>
                    {a.acct_id} · {a.customer_name}
                  </option>
                ))}
              </select>
            </label>

            <fieldset className="text-sm">
              <legend className="text-slate-700">Type</legend>
              <div className="mt-1 grid grid-cols-2 gap-2">
                {(["D", "W"] as const).map((t) => (
                  <label
                    key={t}
                    className={`cursor-pointer rounded-md border px-3 py-2 text-center ${
                      type === t ? "border-slate-900 bg-slate-900 text-white" : "border-slate-300 bg-white"
                    }`}
                  >
                    <input type="radio" name="type" value={t} checked={type === t} onChange={() => setType(t)} className="sr-only" />
                    {t === "D" ? "Deposit" : "Withdrawal"}
                  </label>
                ))}
              </div>
            </fieldset>

            <label className="block text-sm">
              <span className="text-slate-700">Amount (₱)</span>
              <input
                value={amount}
                onChange={(e) => {
                  setAmount(e.target.value);
                  setFormError("");
                }}
                inputMode="decimal"
                placeholder="1500.00"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2"
              />
            </label>

            <ErrorNote message={formError} />
            {saved && <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{saved}</p>}

            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60"
            >
              {busy ? "Saving…" : "Save transaction"}
            </button>
          </form>
        </Card>

        <Card title={`Pending for tonight's batch (${pending.length})`}>
          {pending.length === 0 ? (
            <Empty>Nothing pending. New transactions appear here until the batch runs.</Empty>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className={th}>#</th>
                    <th className={th}>Account</th>
                    <th className={th}>Type</th>
                    <th className={`${th} text-right`}>Amount</th>
                    <th className={th}>Entered</th>
                    <th className={th}>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {pending.map((t) => (
                    <tr key={t.id}>
                      <td className={`${td} text-slate-400`}>{t.id}</td>
                      <td className={`${td} font-mono text-xs`}>{t.account}</td>
                      <td className={td}>{t.type_display}</td>
                      <td className={`${td} text-right`}>{money(t.amount)}</td>
                      <td className={td}>
                        {when(t.created_at)}
                        {t.created_by && <span className="text-slate-400"> · {t.created_by}</span>}
                      </td>
                      <td className={td}>
                        <StatusBadge status={t.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

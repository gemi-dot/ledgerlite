"use client";

import { useCallback, useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { Card, Empty, ErrorNote, Stat, StatusBadge, td, th } from "@/components/ui";
import { api, type Account, type BatchRun, type Transaction } from "@/lib/api";
import { money, when } from "@/lib/format";

export default function BatchPage() {
  return <AppShell allow={["admin"]}>{() => <EndOfDay />}</AppShell>;
}

type PageData = { runs: BatchRun[]; accounts: Account[]; txns: Transaction[] };

async function fetchPageData(): Promise<PageData> {
  const [runs, accounts, txns] = await Promise.all([
    api<BatchRun[]>("/api/batch/runs/"),
    api<Account[]>("/api/accounts/"),
    api<Transaction[]>("/api/transactions/"),
  ]);
  return { runs, accounts, txns };
}

function EndOfDay() {
  const [data, setData] = useState<PageData>({ runs: [], accounts: [], txns: [] });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const show = useCallback((d: PageData, selectId?: number) => {
    setData(d);
    setSelectedId(selectId ?? d.runs[0]?.id ?? null);
  }, []);

  useEffect(() => {
    fetchPageData()
      .then((d) => show(d))
      .catch((err) => setError(err.message));
  }, [show]);

  const { runs, accounts, txns } = data;
  const selected = runs.find((r) => r.id === selectedId) ?? null;
  const runTxns = txns.filter((t) => t.batch_run === selectedId);
  const pendingCount = txns.filter((t) => t.status === "PENDING").length;

  async function runBatch() {
    setRunning(true);
    setError("");
    try {
      const run = await api<BatchRun>("/api/batch/run/", { method: "POST" });
      show(await fetchPageData(), run.id);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setRunning(false);
    }
  }

  const rejected = runTxns.filter((t) => t.status === "REJECTED");
  const netMovement = runTxns
    .filter((t) => t.status === "POSTED")
    .reduce((sum, t) => sum + (t.type === "D" ? 1 : -1) * Number(t.amount), 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">End of day</h1>
          <p className="text-sm text-slate-500">
            {pendingCount} pending transaction{pendingCount === 1 ? "" : "s"}. Running the batch sends them to the
            GnuCOBOL program <span className="font-mono">POSTTXN</span>.
          </p>
        </div>
        <button
          onClick={runBatch}
          disabled={running}
          className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60"
        >
          {running ? "Running COBOL batch…" : "Run end-of-day batch"}
        </button>
      </div>

      <ErrorNote message={error} />

      {!selected ? (
        <Card>
          <Empty>No batch has run yet. Click “Run end-of-day batch” to post the pending transactions.</Empty>
        </Card>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-3 text-sm text-slate-600">
            <StatusBadge status={selected.status} />
            <span>
              Batch #{selected.id} · {when(selected.started_at)}
              {selected.started_by && ` · by ${selected.started_by}`}
            </span>
          </div>

          {selected.status === "FAILED" && (
            <ErrorNote message={`The batch failed and no balances were changed. ${selected.error}`} />
          )}

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Transactions read" value={selected.transactions_read} />
            <Stat label="Posted" value={selected.transactions_posted} tone="good" />
            <Stat label="Rejected" value={selected.transactions_rejected} tone={selected.transactions_rejected ? "bad" : "default"} />
            <Stat label="Net movement" value={money(netMovement)} />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Current balances">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className={th}>Account</th>
                    <th className={th}>Name</th>
                    <th className={`${th} text-right`}>Balance</th>
                  </tr>
                </thead>
                <tbody>
                  {accounts.map((a) => (
                    <tr key={a.acct_id}>
                      <td className={`${td} font-mono text-xs`}>{a.acct_id}</td>
                      <td className={td}>{a.customer_name}</td>
                      <td className={`${td} text-right font-medium`}>{money(a.balance)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>

            <Card title={`Rejected in batch #${selected.id}`}>
              {rejected.length === 0 ? (
                <Empty>Nothing was rejected.</Empty>
              ) : (
                <table className="w-full">
                  <thead>
                    <tr>
                      <th className={th}>Account</th>
                      <th className={th}>Type</th>
                      <th className={`${th} text-right`}>Amount</th>
                      <th className={th}>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rejected.map((t) => (
                      <tr key={t.id}>
                        <td className={`${td} font-mono text-xs`}>{t.account}</td>
                        <td className={td}>{t.type_display}</td>
                        <td className={`${td} text-right`}>{money(t.amount)}</td>
                        <td className={td}>
                          <span className="rounded-md bg-red-100 px-2 py-0.5 text-xs text-red-800">{t.reason.toLowerCase()}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Card>
          </div>

          {selected.report && (
            <Card title="COBOL report (report.txt, exactly as POSTTXN wrote it)">
              <pre className="overflow-x-auto rounded-lg bg-slate-900 p-4 font-mono text-xs leading-relaxed text-slate-100">
                {selected.report}
              </pre>
            </Card>
          )}
        </>
      )}

      {runs.length > 1 && (
        <Card title="Batch history">
          <table className="w-full">
            <thead>
              <tr>
                <th className={th}>Batch</th>
                <th className={th}>Started</th>
                <th className={th}>Status</th>
                <th className={`${th} text-right`}>Read / posted / rejected</th>
                <th className={th}></th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id} className={r.id === selectedId ? "bg-slate-50" : ""}>
                  <td className={td}>#{r.id}</td>
                  <td className={td}>{when(r.started_at)}</td>
                  <td className={td}>
                    <StatusBadge status={r.status} />
                  </td>
                  <td className={`${td} text-right`}>
                    {r.transactions_read} / {r.transactions_posted} / {r.transactions_rejected}
                  </td>
                  <td className={`${td} text-right`}>
                    {r.id !== selectedId && (
                      <button onClick={() => setSelectedId(r.id)} className="text-sm text-slate-700 hover:underline">
                        View
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

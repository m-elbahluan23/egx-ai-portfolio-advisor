import Head from "next/head";
import Link from "next/link";
import { useRouter } from "next/router";
import { useCallback, useEffect, useState } from "react";
import { Plus, Trash2, ChevronRight, PartyPopper, Wallet } from "lucide-react";
import Layout from "@/components/Layout";
import { showToast } from "@/components/Toast";
import { api, positionValue, type Account, type Position } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

type Row = Account & { stocks: number; count: number };

export default function Accounts() {
  const router = useRouter();
  const { m, money, fill } = useI18n();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [name, setName] = useState("");
  const [purpose, setPurpose] = useState("");
  const [cash, setCash] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const accounts = await api.get<Account[]>("/api/accounts");
    const withValues = await Promise.all(accounts.map(async (a) => {
      const { positions } = await api.get<{ positions: Position[] }>(`/api/accounts/${a.id}/positions`);
      return { ...a, stocks: positions.reduce((s, p) => s + positionValue(p), 0), count: positions.length };
    }));
    setRows(withValues);
  }, []);

  useEffect(() => { load().catch(() => setRows([])); }, [load]);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    try {
      const account = await api.send<Account>("POST", "/api/accounts", {
        account_name: name.trim(), account_purpose: purpose.trim() || null, cash_balance: Number(cash) || 0,
      });
      router.push(`/accounts/${account.id}`);
    } catch (err) {
      showToast("error", err instanceof Error ? err.message : m.errorGeneric);
      setBusy(false);
    }
  };

  const remove = async (id: string) => {
    if (!window.confirm(m.accounts.confirmDelete)) return;
    await api.send("DELETE", `/api/accounts/${id}`).catch(() => showToast("error", m.errorGeneric));
    load();
  };

  const grand = (rows ?? []).reduce((s, r) => s + r.stocks + Number(r.cash_balance || 0), 0);

  return (
    <>
      <Head><title>{`${m.appName} - ${m.accounts.title}`}</title></Head>
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-3xl font-bold text-dark">{m.accounts.title}</h1>
              <p className="mt-1 text-gray-600">{m.accounts.subtitle}</p>
            </div>
            {rows && rows.length > 0 && (
              <div className="rounded-xl bg-white px-5 py-3 text-end shadow-sm ring-1 ring-gray-200">
                <p className="text-xs text-gray-500">{m.accounts.portfolioTotal}</p>
                <p className="text-2xl font-bold text-dark">{money(grand)}</p>
              </div>
            )}
          </div>

          {router.query.welcome && (
            <div className="mb-6 flex items-center gap-3 rounded-xl bg-emerald-50 p-4 text-emerald-900 ring-1 ring-emerald-200">
              <PartyPopper className="h-5 w-5 shrink-0" aria-hidden="true" />
              <p>{m.accounts.welcome}</p>
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-3 lg:col-span-2">
              {rows === null && <p className="text-gray-500">{m.loading}</p>}
              {rows?.length === 0 && (
                <div className="flex flex-col items-center rounded-xl border-2 border-dashed border-gray-300 bg-white p-10 text-center">
                  <Wallet className="mb-3 h-10 w-10 text-gray-300" aria-hidden="true" />
                  <p className="text-gray-600">{m.accounts.empty}</p>
                </div>
              )}
              {rows?.map((r) => (
                <div key={r.id} className="flex flex-wrap items-center gap-4 rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
                  <div className="min-w-0 flex-1">
                    <h2 className="text-lg font-semibold text-dark">{r.account_name}</h2>
                    {r.account_purpose && <p className="text-sm text-gray-500">{r.account_purpose}</p>}
                    <p className="mt-1 text-xs text-gray-400">{fill(m.accounts.positions, { n: r.count })}</p>
                  </div>
                  <dl className="grid grid-cols-3 gap-4 text-sm">
                    <div><dt className="text-gray-500">{m.accounts.stocksValue}</dt><dd className="font-medium">{money(r.stocks)}</dd></div>
                    <div><dt className="text-gray-500">{m.account.cash}</dt><dd className="font-medium">{money(Number(r.cash_balance))}</dd></div>
                    <div><dt className="text-gray-500">{m.accounts.total}</dt><dd className="font-semibold text-dark">{money(r.stocks + Number(r.cash_balance))}</dd></div>
                  </dl>
                  <div className="flex gap-2">
                    <Link href={`/accounts/${r.id}`} className="inline-flex items-center gap-1 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-blue-600">
                      {m.accounts.open}<ChevronRight className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
                    </Link>
                    <button onClick={() => remove(r.id)} aria-label={m.delete} className="rounded-lg p-2 text-gray-400 hover:bg-red-50 hover:text-red-600">
                      <Trash2 className="h-5 w-5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <form onSubmit={create} className="h-fit space-y-4 rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
              <h2 className="flex items-center gap-2 text-lg font-semibold text-dark">
                <Plus className="h-5 w-5 text-primary" aria-hidden="true" />{m.accounts.newAccount}
              </h2>
              <Field id="acc-name" label={m.accounts.name}>
                <input id="acc-name" value={name} onChange={(e) => setName(e.target.value)} placeholder={m.accounts.namePlaceholder} required className="input" />
              </Field>
              <Field id="acc-purpose" label={m.accounts.purpose}>
                <input id="acc-purpose" value={purpose} onChange={(e) => setPurpose(e.target.value)} className="input" />
              </Field>
              <Field id="acc-cash" label={m.accounts.cash}>
                <input id="acc-cash" type="number" min="0" inputMode="decimal" value={cash} onChange={(e) => setCash(e.target.value)} className="input" dir="ltr" />
              </Field>
              <button type="submit" disabled={busy || !name.trim()} className="w-full rounded-lg bg-ai-accent py-2.5 font-semibold text-white hover:bg-purple-700 disabled:opacity-40">
                {m.accounts.create}
              </button>
            </form>
          </div>
        </div>
      </Layout>
    </>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-gray-700">{label}</label>
      {children}
    </div>
  );
}

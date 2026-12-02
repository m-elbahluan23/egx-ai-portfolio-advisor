import Head from "next/head";
import Link from "next/link";
import { useRouter } from "next/router";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Plus, Trash2, Pencil, Check, X } from "lucide-react";
import Layout from "@/components/Layout";
import { showToast } from "@/components/Toast";
import { api, positionValue, type Account, type Instrument, type Position } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function AccountPage() {
  const router = useRouter();
  const id = typeof router.query.id === "string" ? router.query.id : null;
  const { m, money, number, dir } = useI18n();
  const [account, setAccount] = useState<Account | null | undefined>(undefined);
  const [positions, setPositions] = useState<Position[]>([]);
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [symbol, setSymbol] = useState("");
  const [qty, setQty] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editQty, setEditQty] = useState("");
  const [editingCash, setEditingCash] = useState(false);
  const [cash, setCash] = useState("");

  const load = useCallback(async () => {
    if (!id) return;
    const accounts = await api.get<Account[]>("/api/accounts");
    setAccount(accounts.find((a) => a.id === id) ?? null);
    const { positions } = await api.get<{ positions: Position[] }>(`/api/accounts/${id}/positions`);
    setPositions(positions);
  }, [id]);

  useEffect(() => { load().catch(() => setAccount(null)); }, [load]);
  useEffect(() => { api.get<Instrument[]>("/api/instruments").then(setInstruments).catch(() => undefined); }, []);

  const addPosition = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id || !symbol.trim() || !(Number(qty) > 0)) return;
    try {
      await api.send("POST", "/api/positions", { account_id: id, symbol: symbol.trim().toUpperCase(), quantity: Number(qty) });
      setSymbol(""); setQty("");
      load();
    } catch (err) {
      showToast("error", err instanceof Error ? err.message : m.errorGeneric);
    }
  };

  const saveQty = async (positionId: string) => {
    await api.send("PUT", `/api/positions/${positionId}`, { quantity: Number(editQty) }).catch(() => showToast("error", m.errorGeneric));
    setEditingId(null);
    load();
  };

  const removePosition = async (positionId: string) => {
    await api.send("DELETE", `/api/positions/${positionId}`).catch(() => showToast("error", m.errorGeneric));
    load();
  };

  const saveCash = async () => {
    if (!id) return;
    await api.send("PUT", `/api/accounts/${id}`, { cash_balance: Number(cash) || 0 }).catch(() => showToast("error", m.errorGeneric));
    setEditingCash(false);
    load();
  };

  const stocks = positions.reduce((s, p) => s + positionValue(p), 0);
  const BackIcon = dir === "rtl" ? ArrowRight : ArrowLeft;

  return (
    <>
      <Head><title>{`${m.appName} - ${account?.account_name ?? m.accounts.title}`}</title></Head>
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <Link href="/accounts" className="mb-4 inline-flex items-center gap-2 text-sm font-medium text-primary hover:underline">
            <BackIcon className="h-4 w-4" aria-hidden="true" />{m.account.back}
          </Link>

          {account === undefined && <p className="text-gray-500">{m.loading}</p>}
          {account === null && <p className="text-gray-600">{m.account.notFound}</p>}

          {account && (
            <>
              <h1 className="text-3xl font-bold text-dark">{account.account_name}</h1>
              {account.account_purpose && <p className="mt-1 text-gray-600">{account.account_purpose}</p>}

              <div className="my-6 grid gap-4 sm:grid-cols-3">
                <div className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
                  <div className="flex items-center justify-between">
                    <p className="text-sm text-gray-500">{m.account.cash}</p>
                    {!editingCash && (
                      <button onClick={() => { setCash(String(account.cash_balance)); setEditingCash(true); }} aria-label={m.account.editCash} className="text-gray-400 hover:text-primary">
                        <Pencil className="h-4 w-4" aria-hidden="true" />
                      </button>
                    )}
                  </div>
                  {editingCash ? (
                    <div className="mt-2 flex gap-2">
                      <input type="number" min="0" value={cash} onChange={(e) => setCash(e.target.value)} className="input" dir="ltr" aria-label={m.account.cash} />
                      <button onClick={saveCash} aria-label={m.save} className="rounded-lg bg-primary p-2 text-white"><Check className="h-4 w-4" /></button>
                      <button onClick={() => setEditingCash(false)} aria-label={m.cancel} className="rounded-lg bg-gray-100 p-2"><X className="h-4 w-4" /></button>
                    </div>
                  ) : (
                    <p className="mt-2 text-2xl font-bold text-dark">{money(Number(account.cash_balance))}</p>
                  )}
                </div>
                <div className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
                  <p className="text-sm text-gray-500">{m.account.stocksValue}</p>
                  <p className="mt-2 text-2xl font-bold text-dark">{money(stocks)}</p>
                </div>
                <div className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
                  <p className="text-sm text-gray-500">{m.account.total}</p>
                  <p className="mt-2 text-2xl font-bold text-primary">{money(stocks + Number(account.cash_balance))}</p>
                </div>
              </div>

              <form onSubmit={addPosition} className="mb-6 rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
                <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold text-dark">
                  <Plus className="h-5 w-5 text-primary" aria-hidden="true" />{m.account.addStock}
                </h2>
                <div className="grid gap-3 sm:grid-cols-[2fr_1fr_auto] sm:items-end">
                  <div>
                    <label htmlFor="symbol" className="mb-1 block text-sm font-medium text-gray-700">{m.account.symbol}</label>
                    <input id="symbol" list="egx-symbols" value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder={m.account.symbolPlaceholder} className="input" dir="ltr" required />
                    <datalist id="egx-symbols">
                      {instruments.map((i) => <option key={i.symbol} value={i.symbol}>{i.name}</option>)}
                    </datalist>
                  </div>
                  <div>
                    <label htmlFor="qty" className="mb-1 block text-sm font-medium text-gray-700">{m.account.quantity}</label>
                    <input id="qty" type="number" min="0" step="any" value={qty} onChange={(e) => setQty(e.target.value)} className="input" dir="ltr" required />
                  </div>
                  <button type="submit" className="rounded-lg bg-ai-accent px-6 py-2.5 font-semibold text-white hover:bg-purple-700">{m.account.add}</button>
                </div>
                <p className="mt-2 text-xs text-gray-500">{m.account.symbolHint}</p>
              </form>

              <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-gray-200">
                {positions.length === 0 ? (
                  <p className="p-8 text-center text-gray-500">{m.account.empty}</p>
                ) : (
                  <table className="w-full text-sm">
                    <thead className="bg-gray-50 text-gray-500">
                      <tr>
                        {[m.account.colSymbol, m.account.colName, m.account.colQty, m.account.colPrice, m.account.colValue, m.account.colActions].map((h, i) => (
                          <th key={i} className="px-4 py-3 text-start font-medium">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {positions.map((p) => (
                        <tr key={p.id}>
                          <td className="px-4 py-3 font-semibold text-dark">{p.symbol}</td>
                          <td className="px-4 py-3 text-gray-600">{p.instrument_name}</td>
                          <td className="px-4 py-3">
                            {editingId === p.id ? (
                              <span className="flex gap-1">
                                <input type="number" min="0" step="any" value={editQty} onChange={(e) => setEditQty(e.target.value)} className="input w-28" dir="ltr" aria-label={m.account.quantity} />
                                <button onClick={() => saveQty(p.id)} aria-label={m.save} className="rounded-lg bg-primary p-2 text-white"><Check className="h-4 w-4" /></button>
                                <button onClick={() => setEditingId(null)} aria-label={m.cancel} className="rounded-lg bg-gray-100 p-2"><X className="h-4 w-4" /></button>
                              </span>
                            ) : number(Number(p.quantity), 4)}
                          </td>
                          <td className="px-4 py-3">{p.current_price ? money(Number(p.current_price)) : <span className="text-xs text-gray-400">{m.account.noPrice}</span>}</td>
                          <td className="px-4 py-3 font-medium">{money(positionValue(p))}</td>
                          <td className="px-4 py-3">
                            <span className="flex gap-1">
                              <button onClick={() => { setEditingId(p.id); setEditQty(String(p.quantity)); }} aria-label={m.edit} className="rounded-lg p-2 text-gray-400 hover:bg-gray-100 hover:text-primary">
                                <Pencil className="h-4 w-4" aria-hidden="true" />
                              </button>
                              <button onClick={() => removePosition(p.id)} aria-label={m.delete} className="rounded-lg p-2 text-gray-400 hover:bg-red-50 hover:text-red-600">
                                <Trash2 className="h-4 w-4" aria-hidden="true" />
                              </button>
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </>
          )}
        </div>
      </Layout>
    </>
  );
}

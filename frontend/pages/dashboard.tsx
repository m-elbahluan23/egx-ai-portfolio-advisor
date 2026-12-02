import Head from "next/head";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Pie, PieChart, Cell, ResponsiveContainer, Tooltip, Legend } from "recharts";
import { Wallet, TrendingUp, Banknote, Hourglass, Pencil, ArrowRightCircle } from "lucide-react";
import Layout from "@/components/Layout";
import { PALETTE } from "@/components/Charts";
import { api, positionValue, type Account, type Job, type Position, type User } from "@/lib/api";
import { labelFor, useI18n } from "@/lib/i18n";

type Totals = { total: number; stocks: number; cash: number; byClass: Record<string, number>; positions: number };

export default function Dashboard() {
  const { m, money, fill } = useI18n();
  const [user, setUser] = useState<User | null>(null);
  const [totals, setTotals] = useState<Totals | null>(null);
  const [accountsCount, setAccountsCount] = useState(0);
  const [latestJob, setLatestJob] = useState<Job | null>(null);

  useEffect(() => {
    (async () => {
      const [{ user }, accounts, { jobs }] = await Promise.all([
        api.get<{ user: User }>("/api/user"),
        api.get<Account[]>("/api/accounts"),
        api.get<{ jobs: Job[] }>("/api/jobs"),
      ]);
      setUser(user);
      setAccountsCount(accounts.length);
      setLatestJob(jobs.find((j) => j.status === "completed") ?? null);

      const t: Totals = { total: 0, stocks: 0, cash: 0, byClass: {}, positions: 0 };
      for (const a of accounts) {
        const cash = Number(a.cash_balance || 0);
        t.cash += cash;
        if (cash) t.byClass.cash = (t.byClass.cash || 0) + cash;
        const { positions } = await api.get<{ positions: Position[] }>(`/api/accounts/${a.id}/positions`);
        for (const p of positions) {
          const value = positionValue(p);
          t.stocks += value;
          t.positions += 1;
          const split = p.instrument?.allocation_asset_class ?? {};
          const keys = Object.keys(split);
          if (keys.length === 0) t.byClass.equity = (t.byClass.equity || 0) + value;
          for (const k of keys) t.byClass[k] = (t.byClass[k] || 0) + value * Number(split[k]) / 100;
        }
      }
      t.total = t.stocks + t.cash;
      setTotals(t);
    })().catch(() => undefined);
  }, []);

  const mix = totals
    ? Object.entries(totals.byClass).filter(([, v]) => v > 0).map(([k, v]) => ({ name: labelFor(m, k), value: Math.round(v) }))
    : [];

  let next = { text: m.dashboard.stepAddAccount, href: "/accounts", cta: m.dashboard.goAccounts };
  if (totals && totals.positions > 0) next = { text: m.dashboard.stepRunAnalysis, href: "/advisor-team", cta: m.dashboard.goAdvisors };
  if (latestJob) next = { text: m.dashboard.stepSeeAnalysis, href: `/analysis?job_id=${latestJob.id}`, cta: m.dashboard.goAnalysis };

  const risk = user?.risk_level;
  return (
    <>
      <Head><title>{`${m.appName} - ${m.dashboard.title}`}</title></Head>
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <h1 className="mb-6 text-3xl font-bold text-dark">{m.dashboard.title}</h1>

          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat icon={Wallet} label={m.dashboard.totalValue} value={totals ? money(totals.total) : "…"} />
            <Stat icon={TrendingUp} label={m.dashboard.inStocks} value={totals ? money(totals.stocks) : "…"} />
            <Stat icon={Banknote} label={m.dashboard.cash} value={totals ? money(totals.cash) : "…"} />
            <Stat icon={Hourglass} label={m.dashboard.yearsLeft} value={user ? `${user.years_until_retirement} ${m.units.years}` : "…"} />
          </div>

          <div className="mb-6 flex flex-col items-start justify-between gap-4 rounded-xl bg-gradient-to-r from-primary/10 to-ai-accent/10 p-5 ring-1 ring-primary/20 sm:flex-row sm:items-center">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-primary">{m.dashboard.nextSteps}</p>
              <p className="mt-1 text-dark">{next.text}</p>
            </div>
            <Link href={next.href} className="inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-blue-600">
              {next.cta}<ArrowRightCircle className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
            </Link>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-lg font-semibold text-dark">{m.dashboard.yourPlan}</h2>
                <Link href="/onboarding" className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
                  <Pencil className="h-4 w-4" aria-hidden="true" />{m.dashboard.editAnswers}
                </Link>
              </div>
              {user && risk && (
                <dl className="divide-y divide-gray-100 text-sm">
                  {[
                    [m.dashboard.planAge, `${user.age} ${m.units.years}`],
                    [m.dashboard.planRetire, `${user.retirement_age} ${m.units.years}`],
                    [m.dashboard.planIncome, `${money(Number(user.monthly_income_goal))} ${m.units.perMonth}`],
                    [m.dashboard.planSavings, `${money(Number(user.monthly_savings))} ${m.units.perMonth}`],
                    [m.dashboard.planRisk, m.risk[risk]],
                  ].map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-4 py-2.5">
                      <dt className="text-gray-500">{k}</dt>
                      <dd className="font-medium text-dark">{v}</dd>
                    </div>
                  ))}
                  {user.asset_class_targets && (
                    <p className="pt-3 text-xs text-gray-500">
                      {fill(m.risk.split, { stocks: user.asset_class_targets.equity, safe: user.asset_class_targets.safe })}
                    </p>
                  )}
                </dl>
              )}
            </section>

            <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200 lg:col-span-2">
              <h2 className="mb-4 text-lg font-semibold text-dark">{m.dashboard.mix}</h2>
              {mix.length === 0 ? (
                <p className="py-16 text-center text-gray-500">{m.dashboard.mixEmpty}</p>
              ) : (
                <div dir="ltr">
                  <ResponsiveContainer width="100%" height={280}>
                    <PieChart>
                      <Pie data={mix} dataKey="value" nameKey="name" innerRadius={60} outerRadius={100} paddingAngle={2}>
                        {mix.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                      </Pie>
                      <Tooltip formatter={(v) => money(Number(v))} />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
              <p className="mt-2 text-xs text-gray-400">{fill(m.accounts.positions, { n: totals?.positions ?? 0 })} · {accountsCount} {m.nav.accounts}</p>
            </section>
          </div>
        </div>
      </Layout>
    </>
  );
}

function Stat({ icon: Icon, label, value }: { icon: typeof Wallet; label: string; value: string }) {
  return (
    <div className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
      <div className="flex items-center gap-2 text-sm text-gray-500">
        <Icon className="h-4 w-4" aria-hidden="true" />{label}
      </div>
      <p className="mt-2 text-2xl font-bold text-dark">{value}</p>
    </div>
  );
}

import Head from "next/head";
import { useRouter } from "next/router";
import { useEffect, useState, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, Check, Languages, ShieldCheck, Scale, Rocket, type LucideIcon } from "lucide-react";
import { api, type User } from "@/lib/api";
import { useI18n, type Lang } from "@/lib/i18n";
import { showToast } from "@/components/Toast";

type Risk = "low" | "medium" | "high";
const RISK_SPLIT: Record<Risk, { stocks: number; safe: number; icon: LucideIcon }> = {
  low: { stocks: 40, safe: 60, icon: ShieldCheck },
  medium: { stocks: 60, safe: 40, icon: Scale },
  high: { stocks: 80, safe: 20, icon: Rocket },
};
const TOTAL_STEPS = 5;

// The start-up questions: language, age, money goals, risk level, then a review.
// The advisor does not use any default values: everything comes from these answers.
export default function Onboarding() {
  const router = useRouter();
  const { m, lang, setLang, fill, money, dir } = useI18n();
  const [step, setStep] = useState(1);
  const [age, setAge] = useState("");
  const [retireAge, setRetireAge] = useState("");
  const [income, setIncome] = useState("");
  const [savings, setSavings] = useState("");
  const [risk, setRisk] = useState<Risk | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  // When changing answers later, start from the saved ones
  useEffect(() => {
    api.get<{ user: User }>("/api/user").then(({ user }) => {
      if (!user.onboarded) return;
      if (user.language && lang === null) setLang(user.language);
      setAge(String(user.age ?? ""));
      setRetireAge(String(user.retirement_age ?? ""));
      setIncome(String(user.monthly_income_goal ?? ""));
      setSavings(String(user.monthly_savings ?? ""));
      setRisk(user.risk_level);
    }).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const ageOk = () => {
    const a = Number(age), r = Number(retireAge);
    return a >= 18 && a <= 80 && r > a && r <= 85;
  };
  const moneyOk = () => Number(income) > 0 && savings !== "" && Number(savings) >= 0;

  const canGoOn = [lang !== null, ageOk(), moneyOk(), risk !== null, true][step - 1];

  const goNext = () => {
    if (step === 2 && !ageOk()) return setError(m.onboarding.errAge);
    if (step === 3 && !moneyOk()) return setError(m.onboarding.errMoney);
    setError("");
    setStep((s) => Math.min(TOTAL_STEPS, s + 1));
  };

  const finish = async () => {
    setSaving(true);
    try {
      await api.send("POST", "/api/onboarding", {
        language: lang,
        age: Number(age),
        retirement_age: Number(retireAge),
        monthly_income_goal: Number(income),
        monthly_savings: Number(savings),
        risk_level: risk,
      });
      router.push("/accounts?welcome=1");
    } catch (e) {
      showToast("error", e instanceof Error ? e.message : m.errorGeneric);
      setSaving(false);
    }
  };

  const BackIcon = dir === "rtl" ? ArrowRight : ArrowLeft;
  const NextIcon = dir === "rtl" ? ArrowLeft : ArrowRight;

  return (
    <>
      <Head><title>{`${m.appName} - ${m.onboarding.title}`}</title></Head>
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-gray-50 px-4 py-10">
        <div className="mx-auto max-w-2xl">
          <div className="mb-8 text-center">
            <p className="text-2xl font-bold text-dark">{m.appName} <span className="text-primary">{m.appTagline}</span></p>
            <h1 className="mt-6 text-3xl font-bold text-dark">{m.onboarding.title}</h1>
            <p className="mt-2 text-gray-600">{m.onboarding.subtitle}</p>
          </div>

          {/* progress */}
          <div className="mb-2 flex gap-2" aria-hidden="true">
            {Array.from({ length: TOTAL_STEPS }, (_, i) => (
              <div key={i} className={`h-1.5 flex-1 rounded-full ${i < step ? "bg-primary" : "bg-gray-200"}`} />
            ))}
          </div>
          <p className="mb-4 text-sm text-gray-500">{fill(m.onboarding.step, { n: step, total: TOTAL_STEPS })}</p>

          <div className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-gray-200 sm:p-8">
            {step === 1 && (
              <Question title={m.onboarding.languageQ} hint={m.onboarding.languageHint}>
                <div className="grid gap-3 sm:grid-cols-2">
                  {([["en", "English"], ["ar", "العربية"]] as [Lang, string][]).map(([code, label]) => (
                    <Choice key={code} selected={lang === code} onClick={() => setLang(code)} icon={Languages} title={label} />
                  ))}
                </div>
              </Question>
            )}

            {step === 2 && (
              <Question title={m.onboarding.ageQ} hint={m.onboarding.ageHint}>
                <div className="grid gap-4 sm:grid-cols-2">
                  <NumberField id="age" label={m.onboarding.age} value={age} onChange={setAge} suffix={m.units.years} />
                  <NumberField id="retire" label={m.onboarding.retirementAge} value={retireAge} onChange={setRetireAge} suffix={m.units.years} />
                </div>
              </Question>
            )}

            {step === 3 && (
              <Question title={m.onboarding.moneyQ}>
                <div className="grid gap-5">
                  <NumberField id="income" label={m.onboarding.incomeGoal} hint={m.onboarding.incomeHint} value={income} onChange={setIncome} suffix={`EGP ${m.units.perMonth}`} />
                  <NumberField id="savings" label={m.onboarding.savings} hint={m.onboarding.savingsHint} value={savings} onChange={setSavings} suffix={`EGP ${m.units.perMonth}`} />
                </div>
              </Question>
            )}

            {step === 4 && (
              <Question title={m.onboarding.riskQ} hint={m.onboarding.riskHint}>
                <div className="grid gap-3">
                  {(["low", "medium", "high"] as Risk[]).map((r) => (
                    <Choice
                      key={r}
                      selected={risk === r}
                      onClick={() => setRisk(r)}
                      icon={RISK_SPLIT[r].icon}
                      title={m.risk[r]}
                      description={m.risk[`${r}Desc` as "lowDesc"]}
                      badge={fill(m.risk.split, { stocks: RISK_SPLIT[r].stocks, safe: RISK_SPLIT[r].safe })}
                    />
                  ))}
                </div>
              </Question>
            )}

            {step === 5 && risk && (
              <Question title={m.onboarding.review}>
                <dl className="divide-y divide-gray-100 rounded-lg border border-gray-200">
                  {[
                    [m.dashboard.planAge, `${age} ${m.units.years}`],
                    [m.dashboard.planRetire, `${retireAge} ${m.units.years}`],
                    [m.dashboard.planIncome, `${money(Number(income))} ${m.units.perMonth}`],
                    [m.dashboard.planSavings, `${money(Number(savings))} ${m.units.perMonth}`],
                    [m.dashboard.planRisk, `${m.risk[risk]} (${fill(m.risk.split, { stocks: RISK_SPLIT[risk].stocks, safe: RISK_SPLIT[risk].safe })})`],
                  ].map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-4 px-4 py-3 text-sm">
                      <dt className="text-gray-500">{k}</dt>
                      <dd className="font-medium text-dark">{v}</dd>
                    </div>
                  ))}
                </dl>
              </Question>
            )}

            {error && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

            <div className="mt-8 flex items-center justify-between">
              <button
                onClick={() => { setError(""); setStep((s) => Math.max(1, s - 1)); }}
                disabled={step === 1}
                className="inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-100 disabled:invisible"
              >
                <BackIcon className="h-4 w-4" aria-hidden="true" />{m.back}
              </button>
              {step < TOTAL_STEPS ? (
                <button
                  onClick={goNext}
                  disabled={!canGoOn}
                  className="inline-flex items-center gap-2 rounded-lg bg-primary px-6 py-2.5 font-semibold text-white hover:bg-blue-600 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {m.next}<NextIcon className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : (
                <button
                  onClick={finish}
                  disabled={saving}
                  className="inline-flex items-center gap-2 rounded-lg bg-ai-accent px-6 py-2.5 font-semibold text-white hover:bg-purple-700 disabled:opacity-50"
                >
                  <Check className="h-4 w-4" aria-hidden="true" />{saving ? m.onboarding.saving : m.onboarding.start}
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

function Question({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <div>
      <h2 className="text-xl font-semibold text-dark">{title}</h2>
      {hint && <p className="mt-1 text-sm text-gray-500">{hint}</p>}
      <div className="mt-5">{children}</div>
    </div>
  );
}

function Choice({ selected, onClick, icon: Icon, title, description, badge }: {
  selected: boolean; onClick: () => void; icon: LucideIcon; title: string; description?: string; badge?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={`flex w-full items-start gap-4 rounded-xl border-2 p-4 text-start transition-colors ${
        selected ? "border-primary bg-primary/5" : "border-gray-200 hover:border-gray-300"
      }`}
    >
      <Icon className={`mt-0.5 h-6 w-6 shrink-0 ${selected ? "text-primary" : "text-gray-400"}`} aria-hidden="true" />
      <span className="flex-1">
        <span className="block font-semibold text-dark">{title}</span>
        {description && <span className="mt-0.5 block text-sm text-gray-600">{description}</span>}
        {badge && <span className="mt-2 inline-block rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-700">{badge}</span>}
      </span>
      {selected && <Check className="h-5 w-5 shrink-0 text-primary" aria-hidden="true" />}
    </button>
  );
}

function NumberField({ id, label, hint, value, onChange, suffix }: {
  id: string; label: string; hint?: string; value: string; onChange: (v: string) => void; suffix?: string;
}) {
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium text-gray-700">{label}</label>
      <div className="mt-1 flex items-center rounded-lg border border-gray-300 focus-within:ring-2 focus-within:ring-primary">
        <input
          id={id}
          type="number"
          inputMode="decimal"
          min="0"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-full rounded-lg bg-transparent px-3 py-2.5 text-dark outline-none"
          dir="ltr"
        />
        {suffix && <span className="whitespace-nowrap px-3 text-sm text-gray-500">{suffix}</span>}
      </div>
      {hint && <p className="mt-1 text-xs text-gray-500">{hint}</p>}
    </div>
  );
}

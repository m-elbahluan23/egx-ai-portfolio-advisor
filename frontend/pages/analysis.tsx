import Head from "next/head";
import Link from "next/link";
import { useRouter } from "next/router";
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { FileText, BarChart3, Landmark, RefreshCw, Info, CircleAlert, ShieldCheck } from "lucide-react";
import Layout from "@/components/Layout";
import { AllocationPie, ChartCard, ConcentrationBars, RetirementBands, SectorBars, TargetCompare, ValueHistory } from "@/components/Charts";
import { api, type Chart, type Job } from "@/lib/api";
import { useI18n, type Lang } from "@/lib/i18n";

type Tab = "report" | "charts" | "retirement";

const CHART_ORDER: { key: string; Component: (p: { chart: Chart }) => React.ReactElement; wide?: boolean }[] = [
  { key: "actual_vs_target", Component: TargetCompare },
  { key: "value_history", Component: ValueHistory },
  { key: "asset_allocation", Component: AllocationPie },
  { key: "concentration", Component: ConcentrationBars },
  { key: "sectors", Component: SectorBars, wide: true },
];

export default function Analysis() {
  const router = useRouter();
  const { m, lang, fill, date, money, number } = useI18n();
  const [job, setJob] = useState<Job | null | undefined>(undefined);
  const [tab, setTab] = useState<Tab>("report");
  const current: Lang = lang ?? "en";

  useEffect(() => {
    if (!router.isReady) return;
    const id = router.query.job_id;
    (async () => {
      if (typeof id === "string") return setJob(await api.get<Job>(`/api/jobs/${id}`));
      const { jobs } = await api.get<{ jobs: Job[] }>("/api/jobs");
      setJob(jobs.find((j) => j.status === "completed") ?? null);
    })().catch(() => setJob(null));
  }, [router.isReady, router.query.job_id]);

  const Missing = () => (
    <p className="flex items-center gap-2 rounded-lg bg-amber-50 p-4 text-amber-900">
      <CircleAlert className="h-5 w-5 shrink-0" aria-hidden="true" />{m.analysis.partMissing}
    </p>
  );
  const LanguageNote = ({ written }: { written?: Lang }) =>
    written && written !== current ? (
      <p className="mb-4 flex items-center gap-2 rounded-lg bg-gray-100 p-3 text-sm text-gray-700">
        <Info className="h-4 w-4 shrink-0" aria-hidden="true" />
        {fill(m.analysis.otherLanguage, { lang: m.analysis.langName[written] })}
      </p>
    ) : null;

  const JudgeNote = ({ judge, written }: { judge: { score: number; feedback: string; attempts?: number }; written?: Lang }) => {
    const tone = judge.score >= 70 ? "bg-emerald-50 text-emerald-800" : judge.score >= 40 ? "bg-amber-50 text-amber-900" : "bg-red-50 text-red-800";
    return (
      <section className={`mt-8 rounded-lg p-4 ${tone}`} aria-label={m.analysis.judgeTitle}>
        <p className="flex items-center gap-2 font-semibold">
          <ShieldCheck className="h-5 w-5 shrink-0" aria-hidden="true" />
          {m.analysis.judgeTitle}: {fill(m.analysis.judgeScore, { score: number(judge.score, 0) })}
        </p>
        <p className="mt-1 text-sm opacity-80">{m.analysis.judgeHint}</p>
        {(judge.attempts ?? 1) > 1 && <p className="mt-1 text-sm opacity-80">{fill(m.analysis.judgeRewritten, { n: judge.attempts ?? 1 })}</p>}
        <p className="mt-2 text-sm" dir={written === "ar" ? "rtl" : "ltr"}>{judge.feedback}</p>
      </section>
    );
  };

  const body = () => {
    if (job === undefined) return <p className="text-gray-500">{m.loading}</p>;
    if (job === null)
      return (
        <div className="rounded-xl bg-white p-10 text-center shadow-sm ring-1 ring-gray-200">
          <p className="mb-4 text-gray-600">{m.analysis.none}</p>
          <Link href="/advisor-team" className="rounded-lg bg-ai-accent px-5 py-2.5 font-semibold text-white">{m.analysis.goAdvisors}</Link>
        </div>
      );
    if (job.status === "pending" || job.status === "running") return <p className="text-gray-600">{m.analysis.notReady}</p>;
    if (job.status === "failed") return <p className="rounded-lg bg-red-50 p-4 text-red-700">{fill(m.analysis.failed, { error: job.error_message ?? "" })}</p>;

    const report = job.report_payload;
    const charts = job.charts_payload;
    const ret = job.retirement_payload;
    const rate = ret?.simulation.success_rate ?? 0;
    const rateLabel = rate >= 85 ? m.retirement.strong : rate >= 70 ? m.retirement.moderate : m.retirement.weak;
    const rateColor = rate >= 85 ? "text-emerald-600" : rate >= 70 ? "text-amber-500" : "text-red-600";

    return (
      <>
        <div className="mb-6 flex flex-wrap gap-1 border-b border-gray-200" role="tablist">
          {([["report", m.analysis.tabReport, FileText], ["charts", m.analysis.tabCharts, BarChart3], ["retirement", m.analysis.tabRetirement, Landmark]] as const).map(([key, label, Icon]) => (
            <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
              className={`-mb-px inline-flex items-center gap-2 border-b-2 px-5 py-3 text-sm font-medium ${tab === key ? "border-primary text-primary" : "border-transparent text-gray-500 hover:text-gray-700"}`}>
              <Icon className="h-4 w-4" aria-hidden="true" />{label}
            </button>
          ))}
        </div>

        {tab === "report" && (report ? (
          <article className="rounded-xl bg-white p-6 shadow-sm ring-1 ring-gray-200 sm:p-8">
            <LanguageNote written={report.language} />
            <div className="report" dir={report.language === "ar" ? "rtl" : "ltr"}>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{report.content}</ReactMarkdown>
            </div>
            {report.judge && <JudgeNote judge={report.judge} written={report.language} />}
          </article>
        ) : <Missing />)}

        {tab === "charts" && (charts ? (
          <div className="grid gap-6 lg:grid-cols-2">
            {CHART_ORDER.filter(({ key }) => charts[key]).map(({ key, Component, wide }) => (
              <div key={key} className={wide ? "lg:col-span-2" : ""}>
                <ChartCard title={m.charts[key as keyof typeof m.charts] as string} explanation={charts[key].explain?.[current]}>
                  <Component chart={charts[key]} />
                </ChartCard>
              </div>
            ))}
          </div>
        ) : <Missing />)}

        {tab === "retirement" && (ret ? (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
                <p className="text-sm text-gray-500">{m.retirement.chance}</p>
                <p className={`mt-2 text-3xl font-bold ${rateColor}`}>{number(rate, 1)}%</p>
                <p className={`text-sm font-medium ${rateColor}`}>{rateLabel}</p>
              </div>
              {([["p10", m.retirement.bad, "text-red-600"], ["p50", m.retirement.middle, "text-primary"], ["p90", m.retirement.good, "text-emerald-600"]] as const).map(([k, label, color]) => (
                <div key={k} className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
                  <p className="text-sm text-gray-500">{m.retirement.atRetirement}</p>
                  <p className={`mt-2 text-2xl font-bold ${color}`}>{money(ret.simulation[`value_at_retirement_${k}`])}</p>
                  <p className={`text-sm font-medium ${color}`}>{label}</p>
                </div>
              ))}
            </div>
            <ChartCard title={m.retirement.rangeTitle} explanation={ret.explain?.[current]}>
              <RetirementBands result={ret} />
            </ChartCard>
            <article className="rounded-xl bg-white p-6 shadow-sm ring-1 ring-gray-200 sm:p-8">
              <LanguageNote written={ret.language} />
              <div className="report" dir={ret.language === "ar" ? "rtl" : "ltr"}>
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{ret.analysis}</ReactMarkdown>
              </div>
            </article>
          </div>
        ) : <Missing />)}
      </>
    );
  };

  return (
    <>
      <Head><title>{`${m.appName} - ${m.analysis.title}`}</title></Head>
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-3xl font-bold text-dark">{m.analysis.title}</h1>
              {job?.completed_at && <p className="mt-1 text-gray-500">{fill(m.analysis.completedOn, { date: date(job.completed_at) })}</p>}
            </div>
            <Link href="/advisor-team" className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 font-semibold text-white hover:bg-blue-600">
              <RefreshCw className="h-4 w-4" aria-hidden="true" />{m.analysis.newAnalysis}
            </Link>
          </div>
          {body()}
        </div>
      </Layout>
    </>
  );
}

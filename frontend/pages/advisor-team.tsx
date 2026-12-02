import Head from "next/head";
import { useRouter } from "next/router";
import { useCallback, useEffect, useRef, useState } from "react";
import { Network, FileText, PieChart, Landmark, Play, Loader2, CheckCircle2, XCircle, type LucideIcon } from "lucide-react";
import Layout from "@/components/Layout";
import { api, type Job } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

type Phase = "idle" | "starting" | "pending" | "running" | "completed" | "failed";

export default function AdvisorTeam() {
  const router = useRouter();
  const { m, fill, date } = useI18n();
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState("");
  const [jobs, setJobs] = useState<Job[]>([]);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const loadJobs = useCallback(() => {
    api.get<{ jobs: Job[] }>("/api/jobs").then(({ jobs }) => setJobs(jobs)).catch(() => undefined);
  }, []);
  useEffect(() => { loadJobs(); return () => { if (timer.current) clearInterval(timer.current); }; }, [loadJobs]);

  const start = async () => {
    setError("");
    setPhase("starting");
    try {
      const { job_id } = await api.send<{ job_id: string }>("POST", "/api/analyze", {});
      setPhase("pending");
      timer.current = setInterval(async () => {
        const job = await api.get<Job>(`/api/jobs/${job_id}`).catch(() => null);
        if (!job) return;
        setPhase(job.status);
        if (job.status === "completed" || job.status === "failed") {
          if (timer.current) clearInterval(timer.current);
          loadJobs();
          if (job.status === "completed") setTimeout(() => router.push(`/analysis?job_id=${job_id}`), 1200);
          else setError(job.error_message ?? "");
        }
      }, 2000);
    } catch (e) {
      setPhase("failed");
      const msg = e instanceof Error ? e.message : "";
      setError(msg.includes("stock") ? m.advisors.needSetup : msg);
    }
  };

  const working = phase === "starting" || phase === "pending" || phase === "running";
  const agents: { key: "planner" | "reporter" | "charter" | "retirement"; icon: LucideIcon; color: string }[] = [
    { key: "planner", icon: Network, color: "text-ai-accent" },
    { key: "reporter", icon: FileText, color: "text-primary" },
    { key: "charter", icon: PieChart, color: "text-emerald-600" },
    { key: "retirement", icon: Landmark, color: "text-amber-500" },
  ];
  // The planner works first, then the other three at the same time
  const isActive = (key: string) => (phase === "pending" && key === "planner") || (phase === "running");

  const statusText: Partial<Record<Phase, string>> = {
    starting: m.advisors.starting, pending: m.advisors.queued, running: m.advisors.running, completed: m.advisors.done,
  };
  const statusColor = { pending: "text-gray-500", running: "text-primary", completed: "text-emerald-600", failed: "text-red-600" };

  return (
    <>
      <Head><title>{`${m.appName} - ${m.advisors.title}`}</title></Head>
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <h1 className="text-3xl font-bold text-dark">{m.advisors.title}</h1>
          <p className="mt-1 mb-8 text-gray-600">{m.advisors.subtitle}</p>

          <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {agents.map(({ key, icon: Icon, color }) => (
              <div key={key} className={`rounded-xl bg-white p-6 shadow-sm ring-1 transition-all ${isActive(key) ? "ring-2 ring-ai-accent animate-glow-pulse" : "ring-gray-200"}`}>
                <Icon className={`mb-4 h-11 w-11 ${color} ${isActive(key) ? "animate-strong-pulse" : ""}`} strokeWidth={1.5} aria-hidden="true" />
                <h2 className={`text-lg font-semibold ${color}`}>{m.advisors[key]}</h2>
                <p className="mt-1 text-sm text-gray-600">{m.advisors[`${key}Desc` as "plannerDesc"]}</p>
              </div>
            ))}
          </div>

          <div className="mb-10 flex flex-col items-center gap-4">
            <button onClick={start} disabled={working}
              className="inline-flex items-center gap-2 rounded-xl bg-ai-accent px-8 py-4 text-lg font-semibold text-white shadow-lg hover:bg-purple-700 disabled:opacity-60">
              {working ? <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" /> : <Play className="h-5 w-5" aria-hidden="true" />}
              {m.advisors.start}
            </button>
            {statusText[phase] && <p className="flex items-center gap-2 text-primary">{phase === "completed" && <CheckCircle2 className="h-5 w-5 text-emerald-600" />}{statusText[phase]}</p>}
            {phase === "failed" && (
              <p className="flex items-center gap-2 rounded-lg bg-red-50 px-4 py-2 text-red-700">
                <XCircle className="h-5 w-5" aria-hidden="true" />{error === m.advisors.needSetup ? error : fill(m.advisors.failed, { error })}
              </p>
            )}
          </div>

          <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
            <h2 className="mb-4 text-lg font-semibold text-dark">{m.advisors.history}</h2>
            {jobs.length === 0 ? <p className="text-gray-500">{m.advisors.noHistory}</p> : (
              <ul className="divide-y divide-gray-100">
                {jobs.map((j) => (
                  <li key={j.id} className="flex items-center justify-between gap-4 py-3 text-sm">
                    <span className="text-gray-600">{date(j.created_at)}</span>
                    <span className={`font-medium ${statusColor[j.status]}`}>{m.advisors.status[j.status]}</span>
                    {j.status === "completed" ? (
                      <button onClick={() => router.push(`/analysis?job_id=${j.id}`)} className="font-medium text-primary hover:underline">{m.advisors.view}</button>
                    ) : <span />}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </Layout>
    </>
  );
}

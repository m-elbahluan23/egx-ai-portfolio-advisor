import Head from "next/head";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Globe, ScanText, MousePointerClick, Keyboard, Hourglass, Wrench, Eye, Info, Server, Code2, Sparkles,
  CheckCircle2, XCircle, Play, Loader2, Bot, FileCode, Clock, BookOpen, ExternalLink, ListChecks, Circle,
  CircleDot, FileText, type LucideIcon,
} from "lucide-react";
import Layout from "@/components/Layout";
import { showToast } from "@/components/Toast";
import { api, type ResearchDoc, type ResearchRun, type ResearchStep, type Todo } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const TOOL_ICONS: Record<string, LucideIcon> = {
  browser_navigate: Globe, browser_navigate_back: Globe, browser_snapshot: ScanText,
  browser_click: MousePointerClick, browser_type: Keyboard, browser_press_key: Keyboard, browser_wait_for: Hourglass,
  fetch: FileText,
};
const TODO_STYLE: Record<Todo["status"], { icon: LucideIcon; color: string }> = {
  completed: { icon: CheckCircle2, color: "text-emerald-600" },
  in_progress: { icon: CircleDot, color: "text-primary" },
  pending: { icon: Circle, color: "text-gray-400" },
};
const KIND_STYLE: Record<ResearchStep["kind"], { icon: LucideIcon; color: string }> = {
  info: { icon: Info, color: "bg-gray-100 text-gray-600" },
  mcp: { icon: Server, color: "bg-ai-accent/10 text-ai-accent" },
  tool_call: { icon: Wrench, color: "bg-primary/10 text-primary" },
  tool_result: { icon: Eye, color: "bg-emerald-50 text-emerald-600" },
  code: { icon: Code2, color: "bg-gray-100 text-gray-700" },
  llm: { icon: Sparkles, color: "bg-amber-50 text-amber-600" },
  saved: { icon: CheckCircle2, color: "bg-emerald-50 text-emerald-600" },
  error: { icon: XCircle, color: "bg-red-50 text-red-600" },
  todos: { icon: ListChecks, color: "bg-ai-accent/10 text-ai-accent" },
  result: { icon: Eye, color: "bg-emerald-50 text-emerald-600" },
};

function TodoList({ todos, labels }: { todos: Todo[]; labels: Record<Todo["status"], string> }) {
  return (
    <ul className="mt-2 space-y-1">
      {todos.map((t, i) => {
        const { icon: Icon, color } = TODO_STYLE[t.status] ?? TODO_STYLE.pending;
        return (
          <li key={i} className="flex items-start gap-2 text-sm">
            <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${color}`} aria-label={labels[t.status]} />
            <span className={t.status === "completed" ? "text-gray-500 line-through" : "text-gray-700"} dir="auto">{t.content}</span>
          </li>
        );
      })}
    </ul>
  );
}

export default function Research() {
  const { m, fill, date } = useI18n();
  const [topic, setTopic] = useState("");
  const [mode, setMode] = useState<"mcp" | "simple">("mcp");
  const [run, setRun] = useState<ResearchRun | null>(null);
  const [runs, setRuns] = useState<ResearchRun[]>([]);
  const [docs, setDocs] = useState<ResearchDoc[]>([]);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const bottom = useRef<HTMLDivElement | null>(null);

  const loadLists = useCallback(() => {
    api.get<{ runs: ResearchRun[] }>("/api/research-runs").then((r) => setRuns(r.runs)).catch(() => undefined);
    api.get<{ docs: ResearchDoc[] }>("/api/research-docs").then((r) => setDocs(r.docs)).catch(() => undefined);
  }, []);

  const watch = useCallback((id: string) => {
    if (timer.current) clearInterval(timer.current);
    const poll = async () => {
      const r = await api.get<ResearchRun>(`/api/research-runs/${id}`).catch(() => null);
      if (!r) return;
      setRun(r);
      if (r.status === "completed" || r.status === "failed") {
        if (timer.current) clearInterval(timer.current);
        loadLists();
      }
    };
    poll();
    timer.current = setInterval(poll, 1500);
  }, [loadLists]);

  useEffect(() => { loadLists(); return () => { if (timer.current) clearInterval(timer.current); }; }, [loadLists]);
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [run?.steps?.length]);

  const start = async () => {
    try {
      const { run_id } = await api.send<{ run_id: string }>("POST", "/api/research", { topic: topic.trim() || null, mode });
      watch(run_id);
    } catch (e) {
      showToast("error", e instanceof Error ? e.message : m.errorGeneric);
    }
  };

  const busy = run?.status === "pending" || run?.status === "running";
  const plan = [...(run?.steps ?? [])].reverse().find((s) => s.kind === "todos" && s.todos?.length)?.todos;

  const stepLabel = (s: ResearchStep) => {
    if (s.kind === "tool_call" && s.tool) return (m.research.tools as Record<string, string>)[s.tool] ?? s.tool;
    if (s.kind === "info" || s.kind === "code" || s.kind === "llm") return s.title;
    return m.research.step[s.kind as keyof typeof m.research.step] ?? s.title;
  };

  return (
    <>
      <Head><title>{`${m.appName} - ${m.research.title}`}</title></Head>
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <h1 className="text-3xl font-bold text-dark">{m.research.title}</h1>
          <p className="mt-1 mb-6 text-gray-600">{m.research.subtitle}</p>

          <div className="grid gap-6 lg:grid-cols-3">
            {/* Start form */}
            <section className="h-fit space-y-4 rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
              <div>
                <label htmlFor="topic" className="mb-1 block text-sm font-medium text-gray-700">{m.research.topic}</label>
                <input id="topic" value={topic} onChange={(e) => setTopic(e.target.value)} placeholder={m.research.topicPlaceholder} className="input" />
              </div>
              <fieldset>
                <legend className="mb-2 text-sm font-medium text-gray-700">{m.research.mode}</legend>
                <div className="space-y-2">
                  {([["mcp", Bot, m.research.modeMcp, m.research.modeMcpDesc], ["simple", FileCode, m.research.modeSimple, m.research.modeSimpleDesc]] as const).map(([key, Icon, label, desc]) => (
                    <label key={key} className={`flex cursor-pointer gap-3 rounded-lg border-2 p-3 ${mode === key ? "border-primary bg-primary/5" : "border-gray-200"}`}>
                      <input type="radio" name="mode" value={key} checked={mode === key} onChange={() => setMode(key)} className="sr-only" />
                      <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${mode === key ? "text-primary" : "text-gray-400"}`} aria-hidden="true" />
                      <span>
                        <span className="block font-semibold text-dark">{label}</span>
                        <span className="block text-xs text-gray-600">{desc}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
              <button onClick={start} disabled={busy} className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-ai-accent py-2.5 font-semibold text-white hover:bg-purple-700 disabled:opacity-50">
                {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Play className="h-4 w-4" aria-hidden="true" />}
                {m.research.start}
              </button>
            </section>

            {/* Live steps */}
            <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between gap-3">
                <h2 className="text-lg font-semibold text-dark">{m.research.live}</h2>
                {busy && <span className="inline-flex items-center gap-2 text-sm text-primary"><Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />{run?.status === "pending" ? m.research.waiting : m.research.working}</span>}
              </div>

              {plan && (
                <div className="mb-4 rounded-lg bg-ai-accent/5 p-3 ring-1 ring-ai-accent/20">
                  <p className="flex items-center gap-2 text-sm font-semibold text-ai-accent">
                    <ListChecks className="h-4 w-4" aria-hidden="true" />{m.research.plan}
                  </p>
                  <TodoList todos={plan} labels={m.research.todo} />
                </div>
              )}

              {!run ? <p className="py-10 text-center text-gray-500">{m.research.noSteps}</p> : (
                <ol className="max-h-[32rem] space-y-3 overflow-y-auto pe-1">
                  {(run.steps ?? []).map((s, i) => {
                    const style = KIND_STYLE[s.kind] ?? KIND_STYLE.info;
                    const Icon = (s.kind === "tool_call" && s.tool && TOOL_ICONS[s.tool]) || style.icon;
                    const isUrl = /^https?:\/\//.test(s.detail);
                    return (
                      <li key={i} className="flex gap-3">
                        <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${style.color}`}>
                          <Icon className="h-4 w-4" aria-hidden="true" />
                        </span>
                        <div className="min-w-0 flex-1 rounded-lg bg-gray-50 p-3">
                          <div className="flex flex-wrap items-baseline justify-between gap-2">
                            <p className="text-sm font-semibold text-dark">
                              {stepLabel(s)}
                              {s.tool && <code className="ms-2 rounded bg-white px-1.5 py-0.5 text-xs font-normal text-gray-500 ring-1 ring-gray-200">{s.tool}</code>}
                            </p>
                            <span className="text-xs text-gray-400">{new Date(s.at).toLocaleTimeString()}</span>
                          </div>
                          {s.kind === "todos" && s.todos ? <TodoList todos={s.todos} labels={m.research.todo} /> : s.detail && (isUrl ? (
                            <a href={s.detail} target="_blank" rel="noreferrer" className="mt-1 block break-all text-sm text-primary hover:underline" dir="ltr">{s.detail}</a>
                          ) : (
                            <p className="mt-1 break-words text-sm text-gray-600" dir="auto">{s.detail}</p>
                          ))}
                        </div>
                      </li>
                    );
                  })}
                  <div ref={bottom} />
                </ol>
              )}

              {run?.status === "failed" && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{fill(m.research.failed, { error: run.error ?? "" })}</p>}
              {run?.status === "completed" && run.result && (
                <div className={`mt-4 rounded-lg p-4 ring-1 ${run.result.saved ? "bg-emerald-50 ring-emerald-200" : "bg-amber-50 ring-amber-200"}`}>
                  <p className={`mb-2 flex items-center gap-2 font-semibold ${run.result.saved ? "text-emerald-800" : "text-amber-800"}`}>
                    {run.result.saved ? <CheckCircle2 className="h-5 w-5" /> : <Info className="h-5 w-5" />}
                    {run.result.saved ? m.research.saved : m.research.notSaved}
                  </p>
                  <p className="font-medium text-dark" dir="auto">{run.result.topic}</p>
                  <p className="mt-2 whitespace-pre-line text-sm text-gray-700" dir="auto">{run.result.analysis}</p>
                  {run.result.sources?.length > 0 && <Sources urls={run.result.sources} label={m.research.sources} />}
                </div>
              )}
            </section>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
              <h2 className="mb-4 text-lg font-semibold text-dark">{m.research.history}</h2>
              {runs.length === 0 ? <p className="text-gray-500">{m.research.noRuns}</p> : (
                <ul className="divide-y divide-gray-100">
                  {runs.map((r) => (
                    <li key={r.id}>
                      <button onClick={() => watch(r.id)} className={`flex w-full items-center gap-3 py-3 text-start text-sm hover:bg-gray-50 ${run?.id === r.id ? "bg-primary/5" : ""}`}>
                        {r.status === "completed" ? <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" /> : r.status === "failed" ? <XCircle className="h-4 w-4 shrink-0 text-red-600" /> : <Loader2 className="h-4 w-4 shrink-0 animate-spin text-primary" />}
                        <span className="min-w-0 flex-1">
                          <span className="block truncate font-medium text-dark" dir="auto">{r.result?.topic ?? r.topic ?? "—"}</span>
                          <span className="block text-xs text-gray-500">
                            {date(r.created_at)} · {r.mode.toUpperCase()} · {fill(m.research.steps, { n: r.step_count ?? 0 })} ·{" "}
                            {r.trigger === "schedule" ? <><Clock className="inline h-3 w-3" /> {m.research.scheduled}</> : m.research.manual}
                          </span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
              <h2 className="flex items-center gap-2 text-lg font-semibold text-dark"><BookOpen className="h-5 w-5 text-primary" aria-hidden="true" />{m.research.knowledge}</h2>
              <p className="mb-4 text-sm text-gray-500">{m.research.knowledgeHint}</p>
              {docs.length === 0 ? <p className="text-gray-500">{m.research.noDocs}</p> : (
                <ul className="max-h-[28rem] space-y-3 overflow-y-auto pe-1">
                  {docs.map((d) => (
                    <li key={d.id} className="rounded-lg bg-gray-50 p-3">
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <p className="font-medium text-dark" dir="auto">{d.metadata.topic ?? "—"}</p>
                        <span className="text-xs text-gray-400">{date(d.created_at)}{d.metadata.mode ? ` · ${d.metadata.mode.toUpperCase()}` : ""}</span>
                      </div>
                      <p className="mt-1 line-clamp-4 whitespace-pre-line text-sm text-gray-600" dir="auto">{d.text}</p>
                      {d.metadata.sources && d.metadata.sources.length > 0 && <Sources urls={d.metadata.sources} label={m.research.sources} />}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </div>
      </Layout>
    </>
  );
}

function Sources({ urls, label }: { urls: string[]; label: string }) {
  return (
    <div className="mt-2">
      <p className="text-xs font-semibold text-gray-500">{label}</p>
      <ul className="mt-1 space-y-0.5">
        {urls.map((u) => (
          <li key={u}>
            <a href={u} target="_blank" rel="noreferrer" className="inline-flex max-w-full items-center gap-1 text-xs text-primary hover:underline" dir="ltr">
              <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span className="truncate">{u.replace(/^https?:\/\//, "")}</span>
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

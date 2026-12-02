// Charts for the analysis page. Every chart comes with a plain explanation (from the backend)
// in the user's language. Charts are drawn left-to-right in both languages so axes read normally.
import type { ReactNode } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, Pie, PieChart,
  ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Lightbulb } from "lucide-react";
import type { Chart, RetirementResult } from "@/lib/api";
import { labelFor, useI18n } from "@/lib/i18n";

export const PALETTE = ["#209DD7", "#10B981", "#F59E0B", "#753991", "#EF4444", "#06B6D4", "#EC4899", "#84CC16", "#F97316", "#6366F1", "#14B8A6", "#6B7280"];

export function ChartCard({ title, explanation, children }: { title: string; explanation?: string; children: ReactNode }) {
  const { m } = useI18n();
  return (
    <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-gray-200">
      <h3 className="mb-4 text-lg font-semibold text-dark">{title}</h3>
      <div dir="ltr">{children}</div>
      {explanation && (
        <div className="mt-4 flex gap-3 rounded-lg bg-blue-50 p-4 text-sm leading-relaxed text-blue-950">
          <Lightbulb className="mt-0.5 h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
          <div>
            <p className="mb-1 font-semibold">{m.analysis.whatThisShows}</p>
            <p>{explanation}</p>
          </div>
        </div>
      )}
    </section>
  );
}

function useFormat() {
  const { money, number, lang } = useI18n();
  const short = (v: number) =>
    Math.abs(v) >= 1_000_000 ? `${number(v / 1_000_000, 1)}M` : Math.abs(v) >= 1_000 ? `${number(v / 1_000, 0)}k` : number(v);
  return { money, short, lang: lang ?? "en" };
}

export function AllocationPie({ chart }: { chart: Chart }) {
  const { m } = useI18n();
  const { money } = useFormat();
  const data = chart.data.map((d) => ({ ...d, label: labelFor(m, d.key) }));
  return (
    <ResponsiveContainer width="100%" height={300}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="label" innerRadius={60} outerRadius={105} paddingAngle={2}
             label={({ payload }) => `${payload.percent}%`}>
          {data.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
        </Pie>
        <Tooltip formatter={(v) => money(Number(v))} />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  );
}

export function SectorBars({ chart }: { chart: Chart }) {
  const { m } = useI18n();
  const data = chart.data.map((d) => ({ ...d, label: labelFor(m, d.key) }));
  return (
    <ResponsiveContainer width="100%" height={Math.max(220, data.length * 42)}>
      <BarChart data={data} layout="vertical" margin={{ left: 16, right: 40 }}>
        <CartesianGrid strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" unit="%" domain={[0, "dataMax"]} />
        <YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 12 }} />
        <Tooltip formatter={(v) => `${v}%`} />
        <Bar dataKey="percent" name={m.charts.share} radius={[0, 4, 4, 0]} label={{ position: "right", formatter: (v: unknown) => `${v}%`, fontSize: 12 }}>
          {data.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function ConcentrationBars({ chart }: { chart: Chart }) {
  const { m, fill } = useI18n();
  const limit = chart.limit ?? 20;
  return (
    <ResponsiveContainer width="100%" height={Math.max(220, chart.data.length * 40)}>
      <BarChart data={chart.data} layout="vertical" margin={{ left: 8, right: 40 }}>
        <CartesianGrid strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" unit="%" domain={[0, (max: number) => Math.max(limit + 5, Math.ceil(max))]} />
        <YAxis type="category" dataKey="key" width={60} />
        <Tooltip formatter={(v) => `${v}%`} labelFormatter={(k) => chart.data.find((d) => d.key === k)?.name ?? k} />
        <ReferenceLine x={limit} stroke="#EF4444" strokeDasharray="6 4" label={{ value: fill(m.charts.limit, { n: limit }), position: "top", fill: "#EF4444", fontSize: 12 }} />
        <Bar dataKey="percent" name={m.charts.share} radius={[0, 4, 4, 0]} label={{ position: "right", formatter: (v: unknown) => `${v}%`, fontSize: 12 }}>
          {chart.data.map((d, i) => <Cell key={i} fill={d.percent > limit ? "#EF4444" : "#209DD7"} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function ValueHistory({ chart }: { chart: Chart }) {
  const { money, short, lang } = useFormat();
  const monthName = (ym: string) =>
    new Intl.DateTimeFormat(lang === "ar" ? "ar-EG-u-nu-latn" : "en-EG", { month: "short", year: "2-digit" }).format(new Date(`${ym}-01T00:00:00`));
  return (
    <ResponsiveContainer width="100%" height={300}>
      <AreaChart data={chart.data} margin={{ left: 8, right: 16 }}>
        <defs>
          <linearGradient id="historyFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#209DD7" stopOpacity={0.35} />
            <stop offset="100%" stopColor="#209DD7" stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="date" tickFormatter={monthName} />
        <YAxis tickFormatter={short} width={60} domain={["auto", "auto"]} />
        <Tooltip formatter={(v) => money(Number(v))} labelFormatter={(l) => monthName(String(l))} />
        <Area type="monotone" dataKey="value" stroke="#209DD7" strokeWidth={2.5} fill="url(#historyFill)" dot={{ r: 3 }} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function TargetCompare({ chart }: { chart: Chart }) {
  const { m } = useI18n();
  const data = chart.data.map((d) => ({ ...d, label: d.key === "stocks" ? m.charts.stocks : m.charts.safe }));
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} margin={{ top: 20 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" />
        <YAxis unit="%" domain={[0, 100]} />
        <Tooltip formatter={(v) => `${v}%`} />
        <Legend />
        <Bar dataKey="actual" name={m.charts.actual} fill="#209DD7" radius={[4, 4, 0, 0]} label={{ position: "top", formatter: (v: unknown) => `${v}%`, fontSize: 12 }} />
        <Bar dataKey="target" name={m.charts.target} fill="#CBD5E1" radius={[4, 4, 0, 0]} label={{ position: "top", formatter: (v: unknown) => `${v}%`, fontSize: 12 }} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function RetirementBands({ result }: { result: RetirementResult }) {
  const { m } = useI18n();
  const { money, short } = useFormat();
  // Stacked areas: an invisible base up to the bad case, then the band from bad to good case
  const data = result.bands.map((b) => ({ ...b, base: b.p10, band: Math.max(0, b.p90 - b.p10) }));
  return (
    <ResponsiveContainer width="100%" height={340}>
      <ComposedChart data={data} margin={{ left: 8, right: 16, top: 20 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="age" />
        <YAxis tickFormatter={short} width={64} />
        <Tooltip
          content={({ active, payload, label }) => {
            if (!active || !payload?.length) return null;
            const row = payload[0].payload as (typeof data)[number];
            return (
              <div className="rounded-lg border border-gray-200 bg-white p-3 text-sm shadow">
                <p className="mb-1 font-semibold">{m.retirement.age}: {label}</p>
                <p className="text-emerald-700">{m.retirement.good}: {money(row.p90)}</p>
                <p className="text-primary">{m.retirement.middle}: {money(row.p50)}</p>
                <p className="text-red-600">{m.retirement.bad}: {money(row.p10)}</p>
              </div>
            );
          }}
        />
        <Area dataKey="base" stackId="range" stroke="none" fill="transparent" legendType="none" />
        <Area dataKey="band" stackId="range" stroke="none" fill="#209DD7" fillOpacity={0.15} name={`${m.retirement.bad} - ${m.retirement.good}`} />
        <Line dataKey="p90" stroke="#10B981" strokeDasharray="5 4" dot={false} name={m.retirement.good} />
        <Line dataKey="p50" stroke="#209DD7" strokeWidth={3} dot={false} name={m.retirement.middle} />
        <Line dataKey="p10" stroke="#EF4444" strokeDasharray="5 4" dot={false} name={m.retirement.bad} />
        <ReferenceLine x={result.retirement_age} stroke="#753991" strokeDasharray="4 4" label={{ value: m.retirement.retireLine, position: "top", fill: "#753991", fontSize: 12 }} />
        <Legend />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

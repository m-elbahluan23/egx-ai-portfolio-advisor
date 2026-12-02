// Small helpers for calling the API.
import { API_URL } from "./config";

export class ApiError extends Error {}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `${res.status}`;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* not JSON */ }
    throw new ApiError(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string) => fetch(`${API_URL}${path}`).then((r) => handle<T>(r)),
  send: <T>(method: "POST" | "PUT" | "DELETE", path: string, body?: unknown) =>
    fetch(`${API_URL}${path}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    }).then((r) => handle<T>(r)),
};

// ---- Shapes returned by the API ----

export type User = {
  user_id: string;
  language: "en" | "ar" | null;
  onboarded: boolean;
  age: number | null;
  retirement_age: number | null;
  monthly_income_goal: number | null;
  monthly_savings: number | null;
  risk_level: "low" | "medium" | "high" | null;
  years_until_retirement: number | null;
  asset_class_targets: { equity: number; safe: number } | null;
};

export type Instrument = {
  symbol: string;
  name: string;
  instrument_type: string;
  current_price: number | null;
  allocation_asset_class: Record<string, number>;
  allocation_sectors: Record<string, number>;
};

export type Account = {
  id: string;
  account_name: string;
  account_purpose: string | null;
  cash_balance: number;
};

export type Position = {
  id: string;
  account_id: string;
  symbol: string;
  quantity: number;
  instrument_name: string;
  current_price: number | null;
  instrument: Instrument | null;
};

export type Job = {
  id: string;
  status: "pending" | "running" | "completed" | "failed";
  created_at: string;
  completed_at: string | null;
  error_message: string | null;
  report_payload: {
    content: string;
    language?: "en" | "ar";
    // Score from the judge agent (missing when the judge is off or failed)
    judge?: { score: number; feedback: string; passed: boolean; attempts?: number };
  } | null;
  charts_payload: Record<string, Chart> | null;
  retirement_payload: RetirementResult | null;
  summary_payload: { errors?: string[]; portfolio_value?: number; report_score?: number | null } | null;
};

export type Explain = { en: string; ar: string };

export type Chart = {
  kind: "pie" | "bar" | "concentration" | "history" | "compare";
  limit?: number;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: any[];
  explain: Explain;
};

export type RetirementResult = {
  analysis: string;
  language?: "en" | "ar";
  retirement_age: number;
  simulation: {
    success_rate: number;
    value_at_retirement_p10: number;
    value_at_retirement_p50: number;
    value_at_retirement_p90: number;
  };
  bands: { age: number; p10: number; p50: number; p90: number }[];
  explain: Explain;
};

export type ResearchStep = {
  kind: "info" | "mcp" | "tool_call" | "tool_result" | "code" | "llm" | "saved" | "error" | "todos" | "result";
  tool: string | null;
  title: string;
  detail: string;
  at: string;
  // the agent's plan, on "todos" steps (TodoListMiddleware's write_todos)
  todos?: Todo[];
};

export type Todo = { content: string; status: "pending" | "in_progress" | "completed" };

export type ResearchRun = {
  id: string;
  topic: string | null;
  mode: "mcp" | "simple";
  trigger: "manual" | "schedule";
  status: "pending" | "running" | "completed" | "failed";
  steps?: ResearchStep[];
  step_count?: number;
  result: { saved: boolean; topic: string; analysis: string; sources: string[] } | null;
  error: string | null;
  created_at: string;
  finished_at: string | null;
};

export type ResearchDoc = { id: string; text: string; metadata: { topic?: string; sources?: string[]; mode?: string }; created_at: string };

export const positionValue =(p: Position) => Number(p.quantity) * Number(p.current_price || 0);

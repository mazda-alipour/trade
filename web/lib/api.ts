export type Asset = {
  symbol: string;
  market: string;
  timeframe: string;
  bars: number;
  last_ts: string | null;
  last_close: number | null;
};

export type Candle = {
  ts: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

export type Evidence = { kind: string; ref: string; summary: string };

export type SignalCard = {
  id: string;
  asset: string;
  market: string;
  timeframe: string;
  action: "buy" | "sell" | "hold";
  thesis: string;
  evidence: Evidence[];
  confidence: number;
  invalidation: string;
  regime: string;
  risk_notes: string;
  created_at: string;
};

export type AnalystScore = {
  analyst_id: string;
  resolved: number;
  hits: number;
  hit_rate: number;
  brier: number | null;
  calibration: Array<Record<string, number | string>>;
  elo: number;
};

export type RiskState = {
  allocated_capital: number;
  max_monthly_loss_pct: number;
  month_realized_pnl: number;
  kill_switch: boolean;
  monthly_loss_limit?: number;
  halted?: boolean;
  updated_at: string;
};

export type JournalEntry = { id: number; ts: string; body: string };

const TOKEN_KEY = "tf-api-token";

export function getToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem(TOKEN_KEY) || "";
}

export function setToken(token: string) {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem(TOKEN_KEY, token);
  else window.localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api${path}`, { ...init, headers, cache: "no-store" });
  if (response.status === 401) throw new Error("UNAUTHORIZED");
  if (!response.ok) throw new Error(`API ${response.status}`);
  return (await response.json()) as T;
}

export const api = {
  assets: () => request<Asset[]>("/assets"),
  candles: (symbol: string, limit = 180) =>
    request<Candle[]>(`/candles?symbol=${encodeURIComponent(symbol)}&limit=${limit}`),
  signals: () => request<SignalCard[]>("/signals"),
  analysts: () => request<AnalystScore[]>("/analysts"),
  risk: () => request<RiskState>("/risk/state"),
  journal: () => request<JournalEntry[]>("/journal"),
  addJournal: (body: string) =>
    request<{ id: number }>("/journal", { method: "POST", body: JSON.stringify({ body }) }),
  killSwitch: () => request<RiskState>("/risk/kill-switch", { method: "POST" }),
  releaseKillSwitch: () => request<RiskState>("/risk/kill-switch/release", { method: "POST" }),
  verifyLog: () => request<{ valid: boolean; entries: number }>("/log/verify"),
};

export const DEMO_ASSETS: Asset[] = [
  { symbol: "BTCUSDT", market: "crypto", timeframe: "1d", bars: 260, last_ts: "2026-12-20T00:00:00+00:00", last_close: 61240.5 },
  { symbol: "IR_COIN", market: "iran", timeframe: "1d", bars: 260, last_ts: "2026-12-20T00:00:00+00:00", last_close: 742000000 },
  { symbol: "IR_GOLD18", market: "iran", timeframe: "1d", bars: 260, last_ts: "2026-12-20T00:00:00+00:00", last_close: 81500000 },
  { symbol: "USD_IRR", market: "iran", timeframe: "1d", bars: 260, last_ts: "2026-12-20T00:00:00+00:00", last_close: 1085000 },
  { symbol: "XAUUSD", market: "forex", timeframe: "1d", bars: 260, last_ts: "2026-12-20T00:00:00+00:00", last_close: 2482.1 },
];

export function demoCandles(seed = 7, limit = 180, start = 42000, drift = 0.0008, vol = 0.022): Candle[] {
  let state = seed;
  const rand = () => {
    state = (state * 1664525 + 1013904223) % 4294967296;
    return state / 4294967296;
  };
  const gauss = () => (rand() + rand() + rand() + rand() - 2) * 0.8;
  let price = start;
  const out: Candle[] = [];
  const end = new Date("2026-12-20T00:00:00Z").getTime();
  for (let i = 0; i < limit; i++) {
    const ts = new Date(end - (limit - 1 - i) * 86400000).toISOString();
    const wave = Math.sin(i / 18) * 0.006;
    const ret = drift + wave + gauss() * vol;
    const open = price;
    const close = Math.max(0.01, open * (1 + ret));
    const high = Math.max(open, close) * (1 + Math.abs(gauss()) * vol * 0.4);
    const low = Math.min(open, close) * (1 - Math.abs(gauss()) * vol * 0.4);
    out.push({ ts, open, high, low, close, volume: 1000 + rand() * 500 });
    price = close;
  }
  return out;
}

export const DEMO_SIGNALS: SignalCard[] = [
  {
    id: "sig-demo-btc",
    asset: "BTCUSDT",
    market: "crypto",
    timeframe: "1d",
    action: "buy",
    thesis: "SMA10 above SMA30, RSI 58.4, regime trend_up",
    confidence: 0.71,
    invalidation: "close below 58900 or ATR expansion above 3100",
    regime: "trend_up",
    risk_notes: "no objections",
    created_at: "2026-12-20T06:00:00+00:00",
    evidence: [
      { kind: "indicator", ref: "sma10/sma30", summary: "SMA10=60410 SMA30=58920" },
      { kind: "indicator", ref: "rsi14", summary: "RSI=58.40" },
      { kind: "regime", ref: "regime", summary: "regime=trend_up" },
    ],
  },
  {
    id: "sig-demo-coin",
    asset: "IR_COIN",
    market: "iran",
    timeframe: "1d",
    action: "hold",
    thesis: "mixed signals, RSI 49.2, regime range",
    confidence: 0.4,
    invalidation: "break outside SMA30 735000000",
    regime: "range",
    risk_notes: "agents disagree on direction",
    created_at: "2026-12-20T06:00:00+00:00",
    evidence: [
      { kind: "indicator", ref: "sma10/sma30", summary: "SMA10=741000000 SMA30=735000000" },
      { kind: "critic", ref: "critic", summary: "agents disagree on direction" },
    ],
  },
  {
    id: "sig-demo-gold",
    asset: "IR_GOLD18",
    market: "iran",
    timeframe: "1d",
    action: "sell",
    thesis: "SMA10 below SMA30, RSI 41.8, regime trend_down",
    confidence: 0.63,
    invalidation: "close above 82600000",
    regime: "trend_down",
    risk_notes: "no objections",
    created_at: "2026-12-20T06:00:00+00:00",
    evidence: [
      { kind: "indicator", ref: "sma10/sma30", summary: "SMA10=80900000 SMA30=81800000" },
      { kind: "indicator", ref: "rsi14", summary: "RSI=41.80" },
    ],
  },
];

export const DEMO_ANALYSTS: AnalystScore[] = [
  { analyst_id: "telegram:gold_hunter", resolved: 42, hits: 27, hit_rate: 0.643, brier: 0.218, calibration: [], elo: 1584.2 },
  { analyst_id: "telegram:crypto_fa", resolved: 31, hits: 17, hit_rate: 0.548, brier: 0.247, calibration: [], elo: 1512.8 },
  { analyst_id: "x:macro_desk", resolved: 18, hits: 11, hit_rate: 0.611, brier: 0.231, calibration: [], elo: 1541.5 },
];

export const DEMO_RISK: RiskState = {
  allocated_capital: 10000,
  max_monthly_loss_pct: 5,
  month_realized_pnl: -120,
  kill_switch: false,
  monthly_loss_limit: 500,
  halted: false,
  updated_at: "2026-12-20T06:00:00+00:00",
};

export const DEMO_JOURNAL: JournalEntry[] = [
  { id: 2, ts: "2026-12-20T08:10:00+00:00", body: "بررسی سیگنال BTC؛ شرط ابطال ثبت شد." },
  { id: 1, ts: "2026-12-19T17:30:00+00:00", body: "کانال تلگرام gold_hunter به فهرست امتیازدهی اضافه شد." },
];

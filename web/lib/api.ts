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

export type CrawlerMode = "passive" | "active";

export type DataGroup = {
  id: string;
  name: string;
  description: string;
  platform: string;
  category: string;
  mode: CrawlerMode;
  enabled: boolean;
  target: string;
  config: Record<string, unknown>;
  record_count: number;
  last_delivery_at: string | null;
  created_at: string;
  updated_at: string;
};

export type DataPeg = {
  id: string;
  group_id: string;
  name: string;
  kind: string;
  mode: CrawlerMode | null;
  effective_mode: CrawlerMode;
  enabled: boolean;
  target: string;
  cursor: string | null;
  status: string;
  record_count: number;
  last_delivery_at: string | null;
  config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type CrawlerStatus = {
  configured: boolean;
  mode: "live" | "simulated" | "offline" | string;
  reachable: boolean | null;
  base_url_configured: boolean;
  groups: number;
  pegs: number;
  records: number;
  active_streams: string[];
  tasks_total: number;
  tasks_running: number;
  last_sync_at: string | null;
};

export type CrawlerRecord = {
  id: number;
  group_id: string;
  peg_id: string;
  mode: string;
  ts: string;
  payload: Record<string, unknown>;
  snapshot_hash: string;
  ingested_at: string;
};

export type AnalysisTaskStatus = "queued" | "running" | "paused" | "completed" | "failed" | "cancelled";
export type AnalysisTaskKind = "sentiment" | "claim_extraction" | "entity_extraction" | "aggregation" | "custom";

export type TaskEvent = {
  id: number;
  task_id: string;
  ts: string;
  status: string;
  message: string;
  progress: number;
};

export type AnalysisTask = {
  id: string;
  dataset_id?: string | null;
  owner_id?: number | null;
  name: string;
  description: string;
  kind: AnalysisTaskKind;
  group_id: string | null;
  peg_id: string | null;
  status: AnalysisTaskStatus;
  priority: number;
  total_items: number;
  processed_items: number;
  progress: number;
  unit: string;
  batch_size: number;
  config: Record<string, unknown>;
  result: Record<string, unknown> | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  updated_at: string;
  events?: TaskEvent[];
};

export type GroupPayload = {
  id?: string;
  name: string;
  description?: string;
  platform?: string;
  category?: string;
  mode?: CrawlerMode;
  enabled?: boolean;
  target?: string;
};

export type PegPayload = {
  id?: string;
  group_id: string;
  name: string;
  kind?: string;
  mode?: CrawlerMode | null;
  enabled?: boolean;
  target?: string;
};

export type TaskPayload = {
  name: string;
  description?: string;
  kind?: AnalysisTaskKind;
  group_id?: string | null;
  peg_id?: string | null;
  dataset_id?: string | null;
  priority?: number;
  total_items?: number;
  unit?: string;
  batch_size?: number;
};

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
  crawlerStatus: () => request<CrawlerStatus>("/crawler/status"),
  crawlerGroups: () => request<DataGroup[]>("/crawler/groups"),
  crawlerPegs: (groupId?: string) =>
    request<DataPeg[]>(`/crawler/pegs${groupId ? `?group_id=${encodeURIComponent(groupId)}` : ""}`),
  crawlerTasks: () => request<AnalysisTask[]>("/crawler/tasks"),
  crawlerTask: (id: string) => request<AnalysisTask>(`/crawler/tasks/${encodeURIComponent(id)}`),
  crawlerTicks: (pegId: string, limit = 1) =>
    request<CrawlerRecord[]>(`/crawler/pegs/${encodeURIComponent(pegId)}/ticks?limit=${limit}`),
  crawlerRecords: (pegId: string, limit = 30) =>
    request<CrawlerRecord[]>(`/crawler/records?peg_id=${encodeURIComponent(pegId)}&limit=${limit}`),
  createGroup: (payload: GroupPayload) =>
    request<DataGroup>("/crawler/groups", { method: "POST", body: JSON.stringify(payload) }),
  updateGroup: (id: string, payload: Partial<GroupPayload>) =>
    request<DataGroup>(`/crawler/groups/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteGroup: (id: string) =>
    request<{ deleted: boolean; pegs_deleted: number }>(`/crawler/groups/${encodeURIComponent(id)}`, { method: "DELETE" }),
  createPeg: (payload: PegPayload) =>
    request<DataPeg>("/crawler/pegs", { method: "POST", body: JSON.stringify(payload) }),
  updatePeg: (id: string, payload: Partial<PegPayload> & { cursor?: string | null }) =>
    request<DataPeg>(`/crawler/pegs/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deletePeg: (id: string) =>
    request<{ deleted: boolean }>(`/crawler/pegs/${encodeURIComponent(id)}`, { method: "DELETE" }),
  syncPeg: (id: string) =>
    request<{ peg_id: string; group_id: string; pages: number; received: number; stored: number; cursor: string | null; has_more: boolean }>(
      `/crawler/pegs/${encodeURIComponent(id)}/sync`,
      { method: "POST" },
    ),
  syncAllCrawler: () => request<{ results: Array<Record<string, unknown>> }>("/crawler/sync", { method: "POST" }),
  startStream: (id: string) =>
    request<{ peg_id: string; streaming: boolean; status: string }>(`/crawler/pegs/${encodeURIComponent(id)}/stream/start`, { method: "POST" }),
  stopStream: (id: string) =>
    request<{ peg_id: string; streaming: boolean; status: string }>(`/crawler/pegs/${encodeURIComponent(id)}/stream/stop`, { method: "POST" }),
  createTask: (payload: TaskPayload) =>
    request<AnalysisTask>("/crawler/tasks", { method: "POST", body: JSON.stringify(payload) }),
  taskAction: (id: string, action: "start" | "pause" | "resume" | "cancel" | "retry") =>
    request<AnalysisTask>(`/crawler/tasks/${encodeURIComponent(id)}/action`, { method: "POST", body: JSON.stringify({ action }) }),
  deleteTask: (id: string) => request<{ deleted: boolean }>(`/crawler/tasks/${encodeURIComponent(id)}`, { method: "DELETE" }),
  datasets: () => request<DatasetItem[]>("/analysis/datasets"),
  createDataset: (payload: DatasetPayload) =>
    request<DatasetItem>("/analysis/datasets", { method: "POST", body: JSON.stringify(payload) }),
  deleteDataset: (id: string) =>
    request<{ deleted: boolean }>(`/analysis/datasets/${encodeURIComponent(id)}`, { method: "DELETE" }),
  plans: () => request<PlanItem[]>("/plans"),
  createPlan: (payload: PlanPayload) => request<PlanItem>("/plans", { method: "POST", body: JSON.stringify(payload) }),
  updatePlan: (id: string, payload: Partial<PlanPayload>) =>
    request<PlanItem>(`/plans/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deletePlan: (id: string) => request<{ deleted: boolean }>(`/plans/${encodeURIComponent(id)}`, { method: "DELETE" }),
  checkoutPlan: (id: string) =>
    request<CheckoutResponse>(`/plans/${encodeURIComponent(id)}/checkout`, { method: "POST" }),
  orders: () => request<OrderItem[]>("/payments/orders"),
  posts: () => request<FeedPost[]>("/content/posts"),
  createPost: (payload: PostPayload) =>
    request<FeedPost>("/content/posts", { method: "POST", body: JSON.stringify(payload) }),
  updatePost: (id: string, payload: Partial<PostPayload>) =>
    request<FeedPost>(`/content/posts/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deletePost: (id: string) => request<{ deleted: boolean }>(`/content/posts/${encodeURIComponent(id)}`, { method: "DELETE" }),
  sources: () => request<AnalysisSource[]>("/sources"),
  createSource: (payload: SourcePayload) =>
    request<AnalysisSource>("/sources", { method: "POST", body: JSON.stringify(payload) }),
  deleteSource: (id: string) => request<{ deleted: boolean }>(`/sources/${encodeURIComponent(id)}`, { method: "DELETE" }),
  updateSource: (id: string, payload: { auto_publish: boolean }) =>
    request<AnalysisSource>(`/sources/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(payload) }),
  connectSource: (id: string, payload: SourceConnectPayload) =>
    request<AnalysisSource>(`/sources/${encodeURIComponent(id)}/connect`, { method: "POST", body: JSON.stringify(payload) }),
  startXConnect: (id: string) =>
    request<{ authorize_url: string }>(`/sources/${encodeURIComponent(id)}/connect/x/start`, { method: "POST" }),
  disconnectSource: (id: string) =>
    request<AnalysisSource>(`/sources/${encodeURIComponent(id)}/disconnect`, { method: "POST" }),
  adminUsers: () => request<AuthUserRow[]>("/admin/users"),
  setUserRole: (id: number, role: string) =>
    request<AuthUserRow>(`/admin/users/${id}/role`, { method: "PATCH", body: JSON.stringify({ role }) }),
  permissions: () => request<PermissionMatrix>("/admin/permissions"),
  setRolePermissions: (role: string, sections: string[]) =>
    request<PermissionMatrix>(`/admin/permissions/${encodeURIComponent(role)}`, {
      method: "PUT",
      body: JSON.stringify({ sections }),
    }),
  settings: () => request<AppSettings>("/settings"),
  saveSettings: (values: Record<string, string | boolean>) =>
    request<AppSettings>("/settings", { method: "PUT", body: JSON.stringify({ values }) }),
};

export type DatasetItem = {
  id: string;
  owner_id: number;
  name: string;
  kind: "manual" | "file" | "link";
  format: string;
  source_url: string | null;
  rows_count: number;
  preview: unknown[];
  created_at: string;
};

export type DatasetPayload = {
  name: string;
  kind: "manual" | "file" | "link";
  content?: string;
  rows?: unknown[];
  source_url?: string;
};

export type PlanItem = {
  id: string;
  owner_id: number;
  title: string;
  kind: "investment" | "training" | "signal" | "other";
  summary: string;
  description: string;
  price: number;
  duration: string;
  contact_url: string;
  published: boolean;
  created_at: string;
  updated_at: string;
  purchased?: boolean;
  locked?: boolean;
  owned?: boolean;
};

export type OrderItem = {
  id: string;
  plan_id: string;
  buyer_id: number;
  amount_toman: number;
  amount_rial: number;
  authority: string | null;
  status: "pending" | "paid" | "failed" | "canceled";
  ref_id: string | null;
  card_pan: string | null;
  payment_url: string | null;
  sandbox: boolean;
  error: string | null;
  created_at: string;
  paid_at: string | null;
};

export type CheckoutResponse = {
  already_purchased: boolean;
  payment_url: string | null;
  order: OrderItem;
  free: boolean;
};

export type PlanPayload = {
  title: string;
  kind: PlanItem["kind"];
  summary: string;
  description: string;
  price: number;
  duration: string;
  contact_url: string;
  published: boolean;
};

export type FeedPost = {
  id: string;
  owner_id: number;
  kind: "tweet" | "blog";
  title: string;
  slug: string | null;
  category: string;
  body: string;
  published: boolean;
  created_at: string;
  updated_at: string;
  author_name?: string;
  author_role?: string;
  deliveries?: PostDelivery[];
};

export type PostDelivery = {
  id: string;
  post_id: string;
  source_id: string;
  provider: string;
  status: "sent" | "failed";
  error: string | null;
  created_at: string;
  external_post_id?: string | null;
};

export type PostPayload = {
  kind: "tweet" | "blog";
  title: string;
  slug?: string | null;
  category: string;
  body: string;
  cover_url?: string | null;
  published: boolean;
};

export type AnalysisSource = {
  id: string;
  owner_id: number;
  provider: string;
  title: string;
  handle: string;
  url: string;
  description: string;
  created_at: string;
  author_name?: string;
  connected: boolean;
  status: "connected" | "linked";
  external_id?: string | null;
  connected_at?: string | null;
  auto_publish: boolean;
};

export type SourcePayload = {
  provider: string;
  title: string;
  handle: string;
  url: string;
  description: string;
  auto_publish?: boolean;
};

export type SourceConnectPayload = {
  bot_token?: string;
  chat_id?: string;
  access_token?: string;
  auto_publish?: boolean;
};

export type AuthUserRow = {
  id: number;
  phone: string | null;
  email: string | null;
  name: string | null;
  avatar: string | null;
  provider: string;
  role: string;
};

export type PermissionMatrix = {
  roles: string[];
  sections: string[];
  matrix: Record<string, Record<string, boolean>>;
};

export type AppSettingField = {
  key: string;
  group: string;
  group_label: string;
  label: string;
  type: "text" | "url" | "secret" | "bool";
  hint: string;
  value: string | boolean;
  configured: boolean;
  masked: string;
  source: string;
};

export type AppSettings = {
  fields: AppSettingField[];
  updated_at: string | null;
  can_edit: boolean;
  updated?: string[];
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

export const DEMO_CRAWLER_STATUS: CrawlerStatus = {
  configured: false,
  mode: "simulated",
  reachable: true,
  base_url_configured: false,
  groups: 5,
  pegs: 10,
  records: 1268,
  active_streams: ["BTCUSDT"],
  tasks_total: 2,
  tasks_running: 1,
  last_sync_at: "2026-12-21T00:45:00+00:00",
};

export const DEMO_GROUPS: DataGroup[] = [
  { id: "social-telegram", name: "شبکه اجتماعی تلگرام", description: "کانال‌ها و گروه‌های عمومی تلگرام", platform: "telegram", category: "social", mode: "passive", enabled: true, target: "public_channels", config: {}, record_count: 480, last_delivery_at: "2026-12-21T00:40:00+00:00", created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:40:00+00:00" },
  { id: "social-x", name: "شبکه اجتماعی X", description: "پست‌ها و پاسخ‌های کاربران X", platform: "x", category: "social", mode: "passive", enabled: true, target: "public_posts", config: {}, record_count: 320, last_delivery_at: "2026-12-21T00:38:00+00:00", created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:38:00+00:00" },
  { id: "analysts-telegram", name: "تحلیلگران تلگرام", description: "کانال‌های تحلیلگران بازار برای استخراج ادعا", platform: "telegram", category: "analyst", mode: "passive", enabled: true, target: "analyst_channels", config: {}, record_count: 190, last_delivery_at: "2026-12-21T00:35:00+00:00", created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:35:00+00:00" },
  { id: "sentiment-comments", name: "احساسات مردم (کامنت‌ها)", description: "کامنت‌ها و متن‌های شبکه‌های اجتماعی برای تحلیل احساس", platform: "multi", category: "sentiment", mode: "passive", enabled: true, target: "comments", config: {}, record_count: 274, last_delivery_at: "2026-12-21T00:42:00+00:00", created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:42:00+00:00" },
  { id: "market-prices", name: "قیمت لحظه‌ای بازار", description: "استریم قیمت لحظه‌ای برای کریپتو، طلا و ارز", platform: "market", category: "price", mode: "active", enabled: true, target: "live_prices", config: {}, record_count: 4, last_delivery_at: "2026-12-21T00:45:00+00:00", created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:45:00+00:00" },
];

export const DEMO_PEGS: DataPeg[] = [
  { id: "telegram-channels", group_id: "social-telegram", name: "کانال‌ها", kind: "channel", mode: null, effective_mode: "passive", enabled: true, target: "public_channels", cursor: "480", status: "ok", record_count: 280, last_delivery_at: "2026-12-21T00:40:00+00:00", config: {}, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:40:00+00:00" },
  { id: "telegram-groups", group_id: "social-telegram", name: "گروه‌ها", kind: "community", mode: null, effective_mode: "passive", enabled: true, target: "public_groups", cursor: "200", status: "ok", record_count: 200, last_delivery_at: "2026-12-21T00:39:00+00:00", config: {}, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:39:00+00:00" },
  { id: "x-posts", group_id: "social-x", name: "پست‌ها", kind: "posts", mode: null, effective_mode: "passive", enabled: true, target: "public_posts", cursor: "190", status: "ok", record_count: 190, last_delivery_at: "2026-12-21T00:38:00+00:00", config: {}, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:38:00+00:00" },
  { id: "x-replies", group_id: "social-x", name: "پاسخ‌ها", kind: "replies", mode: null, effective_mode: "passive", enabled: true, target: "public_replies", cursor: "130", status: "ok", record_count: 130, last_delivery_at: "2026-12-21T00:37:00+00:00", config: {}, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:37:00+00:00" },
  { id: "telegram-analysts", group_id: "analysts-telegram", name: "تحلیلگران", kind: "channel", mode: null, effective_mode: "passive", enabled: true, target: "analyst_channels", cursor: "190", status: "ok", record_count: 190, last_delivery_at: "2026-12-21T00:35:00+00:00", config: {}, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:35:00+00:00" },
  { id: "instagram-comments", group_id: "sentiment-comments", name: "کامنت‌های اینستاگرام", kind: "comments", mode: null, effective_mode: "passive", enabled: true, target: "instagram", cursor: "160", status: "ok", record_count: 160, last_delivery_at: "2026-12-21T00:42:00+00:00", config: {}, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:42:00+00:00" },
  { id: "x-comments", group_id: "sentiment-comments", name: "کامنت‌های X", kind: "comments", mode: null, effective_mode: "passive", enabled: true, target: "x", cursor: "114", status: "ok", record_count: 114, last_delivery_at: "2026-12-21T00:41:00+00:00", config: {}, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:41:00+00:00" },
  { id: "BTCUSDT", group_id: "market-prices", name: "BTC/USDT", kind: "stream", mode: null, effective_mode: "active", enabled: true, target: "BTCUSDT", cursor: null, status: "streaming", record_count: 2, last_delivery_at: "2026-12-21T00:45:00+00:00", config: { start_price: 61240 }, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:45:00+00:00" },
  { id: "XAUUSD", group_id: "market-prices", name: "XAU/USD", kind: "stream", mode: null, effective_mode: "active", enabled: true, target: "XAUUSD", cursor: null, status: "streaming", record_count: 1, last_delivery_at: "2026-12-21T00:45:00+00:00", config: { start_price: 2482 }, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:45:00+00:00" },
  { id: "IR_COIN", group_id: "market-prices", name: "سکه ایران", kind: "stream", mode: null, effective_mode: "active", enabled: true, target: "IR_COIN", cursor: null, status: "streaming", record_count: 1, last_delivery_at: "2026-12-21T00:45:00+00:00", config: { start_price: 742000000 }, created_at: "2026-12-20T00:00:00+00:00", updated_at: "2026-12-21T00:45:00+00:00" },
];

export const DEMO_TASKS: AnalysisTask[] = [
  {
    id: "task-demo-sentiment",
    name: "تحلیل احساس بر ۱۰۰ میلیون متن کامنت",
    description: "نمونه تسک برای تحلیل احساس داده‌های گروه شبکه‌های اجتماعی",
    kind: "sentiment",
    group_id: "sentiment-comments",
    peg_id: null,
    status: "running",
    priority: 5,
    total_items: 100_000_000,
    processed_items: 35_000_000,
    progress: 35,
    unit: "متن کامنت",
    batch_size: 1000,
    config: {},
    result: { analyzer: "lexicon_v1", simulated: true, sample_size: 120, positive: 48, negative: 31, neutral: 41, bias: 0.142, processed: 35_000_000, total: 100_000_000 },
    error: null,
    created_at: "2026-12-21T00:20:00+00:00",
    started_at: "2026-12-21T00:22:00+00:00",
    finished_at: null,
    updated_at: "2026-12-21T00:45:00+00:00",
  },
  {
    id: "task-demo-claims",
    name: "استخراج ادعای تحلیلگران تلگرام",
    description: "استخراج جهت، دارایی و افق زمانی از پیام‌های تحلیلگران",
    kind: "claim_extraction",
    group_id: "analysts-telegram",
    peg_id: "telegram-analysts",
    status: "completed",
    priority: 6,
    total_items: 12500,
    processed_items: 12500,
    progress: 100,
    unit: "پیام",
    batch_size: 1000,
    config: {},
    result: { analyzer: "builtin_placeholder", simulated: true, kind: "claim_extraction", processed: 12500, total: 12500, completed: true },
    error: null,
    created_at: "2026-12-20T18:00:00+00:00",
    started_at: "2026-12-20T18:01:00+00:00",
    finished_at: "2026-12-20T18:05:00+00:00",
    updated_at: "2026-12-20T18:05:00+00:00",
  },
];

export const DEMO_TICKS: Record<string, CrawlerRecord[]> = {
  BTCUSDT: [
    { id: 1, group_id: "market-prices", peg_id: "BTCUSDT", mode: "active", ts: "2026-12-21T00:45:00+00:00", payload: { symbol: "BTCUSDT", price: 61240.5, volume: 12.4 }, snapshot_hash: "", ingested_at: "2026-12-21T00:45:00+00:00" },
  ],
  XAUUSD: [
    { id: 2, group_id: "market-prices", peg_id: "XAUUSD", mode: "active", ts: "2026-12-21T00:45:00+00:00", payload: { symbol: "XAUUSD", price: 2482.1, volume: 4.1 }, snapshot_hash: "", ingested_at: "2026-12-21T00:45:00+00:00" },
  ],
};

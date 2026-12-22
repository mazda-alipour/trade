"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { CandleChart } from "@/components/CandleChart";
import { ThemeToggle } from "@/components/ThemeToggle";
import { UserAvatar } from "@/components/UserAvatar";
import { BrandMark } from "@/components/BrandMark";
import { authApi, isManager, ROLE_LABELS, type AuthConfig, type AuthUser } from "@/lib/auth";
import { AdminPanel, DatasetsCard, FeedPanel, PlansPanel, SourcesPanel, SettingsPanel } from "@/components/WorkspacePanels";
import {
  api,
  DEMO_ANALYSTS,
  DEMO_ASSETS,
  DEMO_CRAWLER_STATUS,
  DEMO_GROUPS,
  DEMO_JOURNAL,
  DEMO_PEGS,
  DEMO_RISK,
  DEMO_SIGNALS,
  DEMO_TASKS,
  DEMO_TICKS,
  demoCandles,
  setToken,
  type AnalysisTask,
  type AnalysisTaskKind,
  type AnalystScore,
  type Asset,
  type Candle,
  type CrawlerMode,
  type CrawlerRecord,
  type CrawlerStatus,
  type DataGroup,
  type DataPeg,
  type GroupPayload,
  type JournalEntry,
  type DatasetItem,
  type PegPayload,
  type RiskState,
  type SignalCard,
  type TaskPayload,
} from "@/lib/api";
import { TABS, type TabId } from "@/lib/tabs";

const faNum = new Intl.NumberFormat("fa-IR");
const faPct = new Intl.NumberFormat("fa-IR", { style: "percent", maximumFractionDigits: 1 });
const faPrice = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 0 });
const faDecimal = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 2 });
const faCompact = new Intl.NumberFormat("fa-IR", { notation: "compact", maximumFractionDigits: 1 });

function formatCount(value: number): string {
  return value >= 100_000 ? faCompact.format(value) : faNum.format(Math.round(value));
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return `${date.toLocaleDateString("fa-IR")} ${date.toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" })}`;
}

const modeLabel: Record<string, string> = { passive: "پسیو", active: "اکتیو" };
const categoryLabel: Record<string, string> = {
  social: "شبکه اجتماعی",
  analyst: "تحلیلگر",
  sentiment: "احساسات",
  price: "قیمت",
  macro: "کلان",
  other: "سایر",
};
const taskKindLabel: Record<string, string> = {
  sentiment: "تحلیل احساس",
  claim_extraction: "استخراج ادعا",
  entity_extraction: "استخراج موجودیت",
  aggregation: "تجمیع داده",
  custom: "سفارشی",
};
const taskStatusLabel: Record<string, string> = {
  queued: "در صف",
  running: "در حال اجرا",
  paused: "متوقف موقت",
  completed: "تکمیل‌شده",
  failed: "ناموفق",
  cancelled: "لغو‌شده",
};
const taskStatusClass: Record<string, string> = {
  queued: "sg-badge--info",
  running: "sg-badge--success",
  paused: "sg-badge--warning",
  completed: "sg-badge--success",
  failed: "sg-badge--danger",
  cancelled: "sg-badge--info",
};
const crawlerModeClass: Record<string, string> = { live: "sg-badge--success", simulated: "sg-badge--info", offline: "sg-badge--warning" };
const crawlerModeLabel: Record<string, string> = { live: "کرالر متصل", simulated: "شبیه‌ساز محلی", offline: "کرالر آفلاین" };

const actionLabel: Record<string, string> = { buy: "خرید", sell: "فروش", hold: "نگهداری" };
const actionClass: Record<string, string> = {
  buy: "sg-badge--success",
  sell: "sg-badge--danger",
  hold: "sg-badge--info",
};
const marketLabel: Record<string, string> = {
  crypto: "کریپتو",
  iran: "ایران",
  forex: "فارکس",
  tse: "بورس تهران",
  global: "سهام جهانی",
};

function Icon({ name }: { name: string }) {
  const common = { width: 20, height: 20, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  switch (name) {
    case "grid":
      return (
        <svg {...common}>
          <rect x="3" y="3" width="7" height="7" rx="2" />
          <rect x="14" y="3" width="7" height="7" rx="2" />
          <rect x="3" y="14" width="7" height="7" rx="2" />
          <rect x="14" y="14" width="7" height="7" rx="2" />
        </svg>
      );
    case "spark":
      return (
        <svg {...common}>
          <path d="M3 17l5-6 4 3 5-7 4 4" />
          <path d="M3 21h18" />
        </svg>
      );
    case "users":
      return (
        <svg {...common}>
          <circle cx="9" cy="8" r="3" />
          <path d="M3 20a6 6 0 0 1 12 0" />
          <path d="M16 5.5a3 3 0 0 1 0 5.5M18 20a5 5 0 0 0-3-4.6" />
        </svg>
      );
    case "shield":
      return (
        <svg {...common}>
          <path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3z" />
          <path d="M9 12l2 2 4-4" />
        </svg>
      );
    case "book":
      return (
        <svg {...common}>
          <path d="M4 5a2 2 0 0 1 2-2h13v18H6a2 2 0 0 1-2-2V5z" />
          <path d="M8 7h7M8 11h7" />
        </svg>
      );
    case "database":
      return (
        <svg {...common}>
          <ellipse cx="12" cy="5" rx="8" ry="3" />
          <path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5" />
          <path d="M4 12v7c0 1.7 3.6 3 8 3s8-1.3 8-3v-7" />
        </svg>
      );
    case "plug":
      return (
        <svg {...common}>
          <path d="M9 2v6M15 2v6" />
          <path d="M7 8h10v3a5 5 0 0 1-10 0V8z" />
          <path d="M12 16v6" />
        </svg>
      );
    case "layers":
      return (
        <svg {...common}>
          <path d="M12 3l9 5-9 5-9-5 9-5z" />
          <path d="M3 13l9 5 9-5" />
          <path d="M3 17l9 5 9-5" />
        </svg>
      );
    case "home":
      return (
        <svg {...common}>
          <path d="M3 11l9-8 9 8" />
          <path d="M5 10v10h14V10" />
          <path d="M10 20v-6h4v6" />
        </svg>
      );
    case "edit":
      return (
        <svg {...common}>
          <path d="M4 20h4l10-10-4-4L4 16v4z" />
          <path d="M13.5 6.5l4 4" />
        </svg>
      );
    case "menu":
      return (
        <svg {...common}>
          <path d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      );
    case "close":
      return (
        <svg {...common}>
          <path d="M6 6l12 12M18 6L6 18" />
        </svg>
      );
    case "tag":
      return (
        <svg {...common}>
          <path d="M3 12l9-9h8v8l-9 9-8-8z" />
          <circle cx="16" cy="8" r="1.4" />
        </svg>
      );
    case "chat":
      return (
        <svg {...common}>
          <path d="M4 5h16v11H9l-5 4V5z" />
          <path d="M8 9h8M8 12h5" />
        </svg>
      );
    case "link":
      return (
        <svg {...common}>
          <path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" />
          <path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" />
        </svg>
      );
    case "settings":
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="3" />
          <path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9L17 7M7 17l-2.1 2.1" />
        </svg>
      );
    default:
      return (
        <svg {...common}>
          <path d="M12 3v18M5 10l7-7 7 7" />
        </svg>
      );
  }
}

export default function Dashboard({ activeTab }: { activeTab: TabId }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [assets, setAssets] = useState<Asset[]>(DEMO_ASSETS);
  const [signals, setSignals] = useState<SignalCard[]>(DEMO_SIGNALS);
  const [analysts, setAnalysts] = useState<AnalystScore[]>(DEMO_ANALYSTS);
  const [risk, setRisk] = useState<RiskState>(DEMO_RISK);
  const [journal, setJournal] = useState<JournalEntry[]>(DEMO_JOURNAL);
  const [candles, setCandles] = useState<Candle[]>(() => demoCandles());
  const [activeSymbol, setActiveSymbol] = useState("BTCUSDT");
  const [demoMode, setDemoMode] = useState(false);
  const [needsToken, setNeedsToken] = useState(false);
  const [tokenDraft, setTokenDraft] = useState("");
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [taskDataset, setTaskDataset] = useState("");
  const [loading, setLoading] = useState(true);
  const [logCheck, setLogCheck] = useState<{ valid: boolean; entries: number } | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [crawlerStatus, setCrawlerStatus] = useState<CrawlerStatus>(DEMO_CRAWLER_STATUS);
  const [groups, setGroups] = useState<DataGroup[]>(DEMO_GROUPS);
  const [pegs, setPegs] = useState<DataPeg[]>(DEMO_PEGS);
  const [tasks, setTasks] = useState<AnalysisTask[]>(DEMO_TASKS);
  const [ticks, setTicks] = useState<Record<string, CrawlerRecord[]>>(DEMO_TICKS);
  const [crawlerBusy, setCrawlerBusy] = useState<string | null>(null);
  const [taskBusy, setTaskBusy] = useState<string | null>(null);
  const [taskError, setTaskError] = useState("");
  const [taskName, setTaskName] = useState("تحلیل احساس بر ۱۰۰ میلیون متن کامنت");
  const [taskKind, setTaskKind] = useState<AnalysisTaskKind>("sentiment");
  const [taskGroup, setTaskGroup] = useState("sentiment-comments");
  const [taskTotal, setTaskTotal] = useState("100000000");
  const [taskUnit, setTaskUnit] = useState("متن کامنت");
  const [groupName, setGroupName] = useState("");
  const [groupPlatform, setGroupPlatform] = useState("");
  const [groupCategory, setGroupCategory] = useState("social");
  const [groupMode, setGroupMode] = useState<CrawlerMode>("passive");
  const [pegGroup, setPegGroup] = useState("social-telegram");
  const [pegName, setPegName] = useState("");
  const [pegKind, setPegKind] = useState("channel");
  const [pegMode, setPegMode] = useState<"" | CrawlerMode>("");
  const [pegTarget, setPegTarget] = useState("");

  const refreshTicks = useCallback(async (pegList: DataPeg[]) => {
    const active = pegList.filter((p) => p.effective_mode === "active").slice(0, 6);
    const results = await Promise.allSettled(active.map(async (p) => [p.id, await api.crawlerTicks(p.id, 1)] as const));
    setTicks((prev) => {
      const next = { ...prev };
      for (const result of results) {
        if (result.status === "fulfilled" && result.value[1].length > 0) next[result.value[0]] = result.value[1];
      }
      return next;
    });
  }, []);

  const refreshCrawler = useCallback(async () => {
    const sections = config?.sections || [];
    try {
      if (sections.includes("crawler")) {
        const [st, gs, ps] = await Promise.all([api.crawlerStatus(), api.crawlerGroups(), api.crawlerPegs()]);
        setCrawlerStatus(st);
        setGroups(gs);
        setPegs(ps);
        await refreshTicks(ps);
      }
      if (sections.includes("analysis")) {
        setTasks(await api.crawlerTasks());
      }
    } catch {
      /* keep last known state during transient failures */
    }
  }, [refreshTicks, config]);

  const load = useCallback(async () => {
    setLoading(true);
    setNeedsToken(false);
    try {
      const cfg = await authApi.config();
      setConfig(cfg);
      if (!cfg.user) {
        setAuthUser(null);
        setNeedsToken(true);
        setDemoMode(false);
        return;
      }
      setAuthUser(cfg.user);
      const sections = new Set(cfg.sections);
      const [a, s, an, r, j] = await Promise.all([
        api.assets(),
        sections.has("signals") ? api.signals().catch(() => null) : Promise.resolve(null),
        sections.has("analysts") ? api.analysts().catch(() => null) : Promise.resolve(null),
        sections.has("risk") ? api.risk().catch(() => null) : Promise.resolve(null),
        sections.has("journal") ? api.journal().catch(() => null) : Promise.resolve(null),
      ]);
      setAssets(a);
      if (s) setSignals(s);
      if (an) setAnalysts(an);
      if (r) setRisk(r);
      if (j) setJournal(j);
      if (sections.has("crawler")) {
        const [st, gs, ps] = await Promise.all([
          api.crawlerStatus().catch(() => null),
          api.crawlerGroups().catch(() => null),
          api.crawlerPegs().catch(() => null),
        ]);
        if (st) setCrawlerStatus(st);
        if (gs) setGroups(gs);
        if (ps) {
          setPegs(ps);
          void refreshTicks(ps);
        }
      }
      if (sections.has("analysis")) {
        const ts = await api.crawlerTasks().catch(() => null);
        if (ts) setTasks(ts);
      }
      setDemoMode(false);
      const first = a.find((x) => x.symbol === "BTCUSDT") || a[0];
      if (first) {
        setActiveSymbol(first.symbol);
        setCandles(await api.candles(first.symbol, 180));
      }
      try {
        setLogCheck(await api.verifyLog());
      } catch {
        setLogCheck(null);
      }
    } catch (error) {
      if (error instanceof Error && error.message === "UNAUTHORIZED") {
        setNeedsToken(true);
      } else {
        setDemoMode(true);
      }
    } finally {
      setLoading(false);
    }
  }, [refreshTicks]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (demoMode || needsToken) return;
    const sections = config?.sections || [];
    if (!sections.includes("crawler") && !sections.includes("analysis")) return;
    const timer = window.setInterval(() => {
      void refreshCrawler();
    }, 4000);
    return () => window.clearInterval(timer);
  }, [demoMode, needsToken, refreshCrawler, config]);

  async function selectSymbol(symbol: string) {
    setActiveSymbol(symbol);
    if (demoMode) {
      const scale = symbol === "IR_COIN" ? 650000000 : symbol === "IR_GOLD18" ? 72000000 : symbol === "USD_IRR" ? 1020000 : symbol === "XAUUSD" ? 2350 : 42000;
      const vol = symbol === "BTCUSDT" ? 0.022 : 0.01;
      setCandles(demoCandles(symbol.length + scale, 180, scale, 0.0006, vol));
      return;
    }
    try {
      setCandles(await api.candles(symbol, 180));
    } catch {
      setDemoMode(true);
    }
  }

  async function saveToken() {
    setToken(tokenDraft.trim());
    setTokenDraft("");
    await load();
  }

  async function toggleKill() {
    setBusy(true);
    try {
      const next = risk.kill_switch ? await api.releaseKillSwitch() : await api.killSwitch();
      setRisk(next);
    } catch {
      setRisk((r) => ({ ...r, kill_switch: !r.kill_switch, halted: !r.kill_switch }));
    } finally {
      setBusy(false);
    }
  }

  async function submitNote() {
    const body = note.trim();
    if (!body) return;
    try {
      const { id } = await api.addJournal(body);
      setJournal((items) => [{ id, ts: new Date().toISOString(), body }, ...items]);
    } catch {
      setJournal((items) => [{ id: Date.now(), ts: new Date().toISOString(), body }, ...items]);
    }
    setNote("");
  }

  async function syncPeg(pegId: string) {
    setCrawlerBusy(pegId);
    try {
      if (demoMode) {
        const now = new Date().toISOString();
        setPegs((items) => items.map((p) => (p.id === pegId ? { ...p, record_count: p.record_count + 5, status: "ok", last_delivery_at: now, updated_at: now } : p)));
        setCrawlerStatus((st) => ({ ...st, records: st.records + 5, last_sync_at: now }));
      } else {
        await api.syncPeg(pegId);
        await refreshCrawler();
      }
    } catch {
      /* surfaced by polling */
    } finally {
      setCrawlerBusy(null);
    }
  }

  async function syncAllCrawler() {
    setCrawlerBusy("all");
    try {
      if (demoMode) {
        const now = new Date().toISOString();
        const passiveIds = new Set(pegs.filter((p) => p.effective_mode === "passive").map((p) => p.id));
        setPegs((items) => items.map((p) => (passiveIds.has(p.id) ? { ...p, record_count: p.record_count + 5, status: "ok", last_delivery_at: now, updated_at: now } : p)));
        setCrawlerStatus((st) => ({ ...st, records: st.records + passiveIds.size * 5, last_sync_at: now }));
      } else {
        await api.syncAllCrawler();
        await refreshCrawler();
      }
    } catch {
      /* surfaced by polling */
    } finally {
      setCrawlerBusy(null);
    }
  }

  async function startStream(pegId: string) {
    setCrawlerBusy(pegId);
    try {
      if (demoMode) {
        const now = new Date().toISOString();
        setPegs((items) => items.map((p) => (p.id === pegId ? { ...p, status: "streaming", updated_at: now } : p)));
        setCrawlerStatus((st) => ({ ...st, active_streams: Array.from(new Set([...st.active_streams, pegId])) }));
        setTicks((prev) => (prev[pegId]?.length ? prev : { ...prev, [pegId]: [{ id: Date.now(), group_id: "market-prices", peg_id: pegId, mode: "active", ts: now, payload: { symbol: pegId, price: 1000, volume: 1 }, snapshot_hash: "", ingested_at: now }] }));
      } else {
        await api.startStream(pegId);
        await refreshCrawler();
      }
    } catch {
      /* surfaced by polling */
    } finally {
      setCrawlerBusy(null);
    }
  }

  async function stopStream(pegId: string) {
    setCrawlerBusy(pegId);
    try {
      if (demoMode) {
        setPegs((items) => items.map((p) => (p.id === pegId ? { ...p, status: "idle" } : p)));
        setCrawlerStatus((st) => ({ ...st, active_streams: st.active_streams.filter((id) => id !== pegId) }));
      } else {
        await api.stopStream(pegId);
        await refreshCrawler();
      }
    } catch {
      /* surfaced by polling */
    } finally {
      setCrawlerBusy(null);
    }
  }

  async function handleTaskAction(taskId: string, action: "start" | "pause" | "resume" | "cancel" | "retry") {
    setTaskBusy(taskId);
    try {
      if (demoMode) {
        const nextStatus: AnalysisTask["status"] = action === "pause" ? "paused" : action === "cancel" ? "cancelled" : "running";
        setTasks((items) => items.map((t) => (t.id === taskId ? { ...t, status: nextStatus } : t)));
      } else {
        await api.taskAction(taskId, action);
        await refreshCrawler();
      }
    } catch {
      /* surfaced by polling */
    } finally {
      setTaskBusy(null);
    }
  }

  async function submitTask(event: React.FormEvent) {
    event.preventDefault();
    const name = taskName.trim();
    if (!name) return;
    setTaskError("");
    setTaskBusy("create");
    const total = Math.max(1, Number(taskTotal) || 1);
    const payload: TaskPayload = {
      name,
      kind: taskKind,
      group_id: taskGroup || null,
      dataset_id: taskDataset || null,
      total_items: total,
      unit: taskUnit.trim() || "item",
    };
    try {
      if (demoMode) {
        const now = new Date().toISOString();
        setTasks((items) => [
          {
            id: `task-demo-${Date.now()}`,
            name,
            description: "",
            kind: taskKind,
            group_id: taskGroup || null,
            peg_id: null,
            dataset_id: taskDataset || null,
            owner_id: authUser?.id ?? null,
            status: "queued",
            priority: 5,
            total_items: total,
            processed_items: 0,
            progress: 0,
            unit: payload.unit || "item",
            batch_size: 1000,
            config: {},
            result: null,
            error: null,
            created_at: now,
            started_at: null,
            finished_at: null,
            updated_at: now,
          },
          ...items,
        ]);
      } else {
        await api.createTask(payload);
        await refreshCrawler();
      }
      setTaskName("");
    } catch (error) {
      setTaskError(error instanceof Error ? error.message : "خطا در ایجاد تسک");
    } finally {
      setTaskBusy(null);
    }
  }

  async function submitGroup(event: React.FormEvent) {
    event.preventDefault();
    const name = groupName.trim();
    if (!name) return;
    setCrawlerBusy("group");
    const payload: GroupPayload = {
      name,
      platform: groupPlatform.trim(),
      category: groupCategory,
      mode: groupMode,
    };
    try {
      if (demoMode) {
        const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || `group-${Date.now()}`;
        const now = new Date().toISOString();
        setGroups((items) => [...items, { id: slug, name, description: "", platform: payload.platform || "", category: groupCategory, mode: groupMode, enabled: true, target: "", config: {}, record_count: 0, last_delivery_at: null, created_at: now, updated_at: now }]);
      } else {
        await api.createGroup(payload);
        await refreshCrawler();
      }
      setGroupName("");
      setGroupPlatform("");
    } catch {
      /* surfaced by polling */
    } finally {
      setCrawlerBusy(null);
    }
  }

  async function submitPeg(event: React.FormEvent) {
    event.preventDefault();
    const name = pegName.trim();
    if (!name || !pegGroup) return;
    setCrawlerBusy("peg");
    const payload: PegPayload = {
      group_id: pegGroup,
      name,
      kind: pegKind.trim() || "stream",
      mode: pegMode || null,
      target: pegTarget.trim(),
    };
    try {
      if (demoMode) {
        const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || `peg-${Date.now()}`;
        const hostGroup = groups.find((g) => g.id === pegGroup);
        const now = new Date().toISOString();
        setPegs((items) => [
          ...items,
          {
            id: `${pegGroup}-${slug}`,
            group_id: pegGroup,
            name,
            kind: payload.kind || "stream",
            mode: pegMode || null,
            effective_mode: pegMode || hostGroup?.mode || "passive",
            enabled: true,
            target: payload.target || "",
            cursor: null,
            status: "idle",
            record_count: 0,
            last_delivery_at: null,
            config: {},
            created_at: now,
            updated_at: now,
          },
        ]);
      } else {
        await api.createPeg(payload);
        await refreshCrawler();
      }
      setPegName("");
      setPegTarget("");
    } catch {
      /* surfaced by polling */
    } finally {
      setCrawlerBusy(null);
    }
  }

  const stats = useMemo(
    () => [
      { label: "دارایی‌های پایش‌شده", value: faNum.format(assets.length), delta: "۵ بازار", icon: "database", up: true },
      { label: "سیگنال‌های فعال", value: faNum.format(signals.length), delta: `${faNum.format(signals.filter((s) => s.action !== "hold").length)} جهت‌دار`, icon: "spark", up: true },
      { label: "تحلیلگران امتیازدهی‌شده", value: faNum.format(analysts.length), delta: `میانگین برد ${faPct.format(analysts.length ? analysts.reduce((a, x) => a + x.hit_rate, 0) / analysts.length : 0)}`, icon: "users", up: true },
      { label: "سقف ضرر ماهانه", value: `${faNum.format(risk.max_monthly_loss_pct)}٪`, delta: `${faPrice.format(risk.monthly_loss_limit ?? risk.allocated_capital * risk.max_monthly_loss_pct / 100)} واحد`, icon: "shield", up: false },
    ],
    [assets, signals, analysts, risk]
  );

  const activeAsset = assets.find((a) => a.symbol === activeSymbol);
  const halted = risk.halted ?? risk.kill_switch;
  const allowedSections = config?.user ? config.sections : null;
  const allowed = (tab: TabId) => !allowedSections || allowedSections.includes(tab);
  const canViewActive = allowed(activeTab);

  return (
    <div className="sg-app">
      <aside className="sg-sidebar sg-glass" aria-label="ناوبری">
        <div className="sg-sidebar__top">
          <div className="sg-brand">
            <div className="sg-tile" aria-hidden="true">
              <BrandMark />
            </div>
            <div>
              <div className="sg-brand__name">TradeForce</div>
              <div className="sg-brand__sub">ابزار خصوصی تحلیل بازار</div>
            </div>
          </div>
          <button
            type="button"
            className="sg-menu-btn"
            aria-label={menuOpen ? "بستن منو" : "باز کردن منو"}
            aria-expanded={menuOpen}
            aria-controls="sg-nav"
            onClick={() => setMenuOpen((o) => !o)}
          >
            <Icon name={menuOpen ? "close" : "menu"} />
          </button>
        </div>

        <nav id="sg-nav" className={`sg-nav${menuOpen ? " is-open" : ""}`} aria-label="بخش‌های داشبورد">
          <Link href="/" onClick={() => setMenuOpen(false)}>
            <span className="sg-tile" aria-hidden="true"><Icon name="home" /></span>
            خانه
          </Link>
          <Link href="/blog" onClick={() => setMenuOpen(false)}>
            <span className="sg-tile" aria-hidden="true"><Icon name="edit" /></span>
            وبلاگ
          </Link>
          {(config ? TABS.filter((t) => config.sections.includes(t.id)) : TABS).map((t) => (
            <Link
              key={t.id}
              href={t.path}
              id={`tab-${t.id}`}
              aria-current={activeTab === t.id ? "page" : undefined}
              onClick={() => setMenuOpen(false)}
            >
              <span className="sg-tile" aria-hidden="true"><Icon name={t.icon} /></span>
              {t.label}
            </Link>
          ))}
        </nav>

        <div className="sg-sidebar__foot" style={{ marginTop: "auto", display: "grid", gap: "var(--space-3)" }}>
          <div className="sg-badge sg-badge--info" style={{ width: "fit-content" }}>
            <span className="sg-dot" />
            {demoMode ? "حالت نمایشی" : config?.user ? `نقش: ${ROLE_LABELS[config.user.role] || config.user.role}` : "متصل به API"}
          </div>
          <p className="sg-small" style={{ margin: 0 }}>
            هیچ سیگنالی بدون شواهد و شرط ابطال منتشر نمی‌شود.
          </p>
        </div>
      </aside>

      <main className="sg-main">
        <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-3)" }}>
          <div>
            <p className="sg-small" style={{ margin: 0 }}>{TABS.find((t) => t.id === activeTab)?.sub}</p>
            <h1 style={{ margin: 0, fontSize: "var(--text-xl)", fontWeight: 700 }}>{TABS.find((t) => t.id === activeTab)?.title}</h1>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", flexWrap: "wrap" }}>
            {authUser ? (
              <>
                <span className="sg-small sg-public__user sg-user-chip" title={authUser.email || authUser.phone || ""}>
                  <UserAvatar user={authUser} size={26} />
                  <span className="sg-public__user">{authUser.name || authUser.email || authUser.phone}</span>
                </span>
                <button
                  type="button"
                  className="sg-btn sg-btn--glass sg-btn--sm"
                  onClick={() => {
                    void authApi.logout();
                    setAuthUser(null);
                    setConfig(null);
                    setNeedsToken(true);
                  }}
                >
                  خروج
                </button>
              </>
            ) : (
              <Link href="/login?next=/overview" className="sg-btn sg-btn--glass sg-btn--sm">
                ورود
              </Link>
            )}
            <ThemeToggle />
          </div>
        </header>

        {needsToken && (
          <div className="sg-glass sg-card" style={{ display: "flex", gap: "var(--space-3)", alignItems: "center", flexWrap: "wrap" }}>
            <span className="sg-badge sg-badge--warning"><span className="sg-dot" />احراز هویت لازم است</span>
            <Link href="/login?next=/overview" className="sg-btn sg-btn--primary">
              ورود با شماره یا گوگل
            </Link>
            <input
              className="sg-input"
              style={{ flex: "1 1 220px" }}
              type="password"
              placeholder="توکن خصوصی را وارد کنید"
              value={tokenDraft}
              onChange={(e) => setTokenDraft(e.target.value)}
              aria-label="توکن API"
            />
            <button type="button" className="sg-btn sg-btn--primary" onClick={() => void saveToken()}>
              اتصال
            </button>
          </div>
        )}

        {config?.user && !canViewActive && (
          <section className="sg-glass sg-card" role="alert">
            <h3 className="sg-card__title">دسترسی این بخش فعال نیست</h3>
            <p className="sg-muted">نقش شما ({ROLE_LABELS[config.user.role] || config.user.role}) به این بخش دسترسی ندارد. برای تغییر دسترسی با ادمین اصلی هماهنگ کنید.</p>
          </section>
        )}

        {allowed("overview") && activeTab === "overview" && (
          <div id="panel-overview" role="region" aria-labelledby="tab-overview" className="sg-tab-panel">
          <section className="sg-grid-2 sg-rise" style={{ "--i": 0 } as React.CSSProperties}>
            <div className="sg-hero">
              <div>
                <p className="sg-hero__eyebrow">TradeForce · تصمیم بدون شواهد ممنوع</p>
                <h2 className="sg-hero__title">اعتبارسنجی سخت، اجرای کنترل‌شده</h2>
                <p className="sg-hero__text">
                  خروجی‌ها فقط با شواهد، شرط ابطال و عبور از gate آماری (walk-forward/CPCV/DSR/PBO) منتشر می‌شوند؛ اجرای واقعی خودکار با سقف ضرر و kill-switch.
                </p>
              </div>
              <div className="sg-hero__badge">
                <span className="sg-dot" style={{ background: halted ? "#fff" : "#fff" }} />
                {halted ? "ریسک متوقف است" : "ریسک فعال · سقف ۵٪ ماهانه"}
              </div>
            </div>
  
            <div className="sg-glass sg-card sg-card--interactive">
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">وضعیت سیستم</h3>
                  <p className="sg-card__sub">یکپارچگی لاگ تغییرناپذیر و اتصال</p>
                </div>
                <div className="sg-tile" aria-hidden="true"><Icon name="shield" /></div>
              </div>
              <dl className="sg-kv">
                <dt>لاگ تغییرناپذیر</dt>
                <dd>{logCheck ? (logCheck.valid ? "معتبر" : "نامعتبر") : demoMode ? "نمایشی" : "—"}</dd>
                <dt>تعداد رکورد لاگ</dt>
                <dd>{logCheck ? faNum.format(logCheck.entries) : "—"}</dd>
                <dt>سرمایه تخصیص‌یافته</dt>
                <dd>{faPrice.format(risk.allocated_capital)} واحد</dd>
                <dt>سود/زیان محقق‌شده ماه</dt>
                <dd style={{ color: risk.month_realized_pnl < 0 ? "var(--danger)" : "var(--success)" }}>
                  {risk.month_realized_pnl < 0 ? "−" : "+"}{faPrice.format(Math.abs(risk.month_realized_pnl))} واحد
                </dd>
                <dt>وضعیت kill-switch</dt>
                <dd>{risk.kill_switch ? "فعال" : "غیرفعال"}</dd>
              </dl>
              {demoMode && (
                <div className="sg-alert" style={{ marginTop: "var(--space-4)" }}>
                  API در دسترس نیست؛ داده‌های نمایشی برای پیش‌نمایش رابط نشان داده می‌شود.
                </div>
              )}
            </div>
          </section>
  
          <section className="sg-stats">
            {stats.map((s, i) => (
              <div key={s.label} className="sg-glass sg-card sg-card--interactive sg-stat sg-rise" style={{ "--i": i + 1 } as React.CSSProperties}>
                <div>
                  <p className="sg-stat__label">{s.label}</p>
                  <p className="sg-stat__value">{s.value}</p>
                  <span className="sg-small" style={{ marginTop: 4, display: "inline-block" }}>{s.delta}</span>
                </div>
                <div className="sg-tile" aria-hidden="true"><Icon name={s.icon} /></div>
              </div>
            ))}
          </section>
          </div>
        )}

        {allowed("signals") && activeTab === "signals" && (
          <div id="panel-signals" role="region" aria-labelledby="tab-signals" className="sg-tab-panel">
          <section className="sg-grid-2">
            <div className="sg-glass sg-card sg-rise" style={{ "--i": 5 } as React.CSSProperties}>
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">نمودار و شواهد</h3>
                  <p className="sg-card__sub">{activeAsset ? `${activeAsset.symbol} · ${marketLabel[activeAsset.market] ?? activeAsset.market} · ${activeAsset.timeframe}` : activeSymbol}</p>
                </div>
                <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
                  {(demoMode ? DEMO_ASSETS : assets).slice(0, 5).map((a) => (
                    <button
                      key={a.symbol}
                      type="button"
                      onClick={() => void selectSymbol(a.symbol)}
                      className={`sg-btn ${a.symbol === activeSymbol ? "sg-btn--primary" : "sg-btn--glass"}`}
                      style={{ height: 36, paddingInline: "var(--space-3)", fontSize: "var(--text-xs)" }}
                    >
                      {a.symbol}
                    </button>
                  ))}
                </div>
              </div>
              <CandleChart candles={candles} />
            </div>
  
            <div className="sg-glass sg-card sg-rise" style={{ "--i": 6 } as React.CSSProperties}>
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">کارت‌های سیگنال</h3>
                  <p className="sg-card__sub">هر سیگنال: شواهد، اطمینان و شرط ابطال</p>
                </div>
                <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(signals.length)} سیگنال</span>
              </div>
              <div className="sg-stack" style={{ maxHeight: 460, overflowY: "auto", paddingInlineEnd: 4 }}>
                {signals.map((sig) => (
                  <article key={sig.id} className="sg-signal">
                    <div className="sg-signal__top">
                      <div>
                        <span className="sg-signal__asset">{sig.asset}</span>{" "}
                        <span className="sg-small">{marketLabel[sig.market] ?? sig.market} · {sig.timeframe}</span>
                      </div>
                      <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                        <span className="sg-badge sg-badge--info">{sig.regime}</span>
                        <span className={`sg-badge ${actionClass[sig.action] || "sg-badge--info"}`}>
                          <span className="sg-dot" />
                          {actionLabel[sig.action] || sig.action}
                        </span>
                      </div>
                    </div>
                    <p style={{ margin: 0, fontSize: "var(--text-sm)", color: "var(--text-2)" }}>{sig.thesis}</p>
                    <div style={{ display: "flex", gap: "var(--space-3)", flexWrap: "wrap", fontSize: "var(--text-xs)" }}>
                      <span>اطمینان: <strong>{faPct.format(sig.confidence)}</strong></span>
                      <span>ابطال: <strong style={{ color: "var(--warning)" }}>{sig.invalidation}</strong></span>
                    </div>
                    <details>
                      <summary className="sg-small" style={{ cursor: "pointer" }}>شواهد ({faNum.format(sig.evidence.length)})</summary>
                      <ul style={{ margin: "8px 0 0", paddingInlineStart: 18, fontSize: "var(--text-xs)", color: "var(--text-2)" }}>
                        {sig.evidence.map((e, idx) => (
                          <li key={idx}><strong>{e.kind}</strong> · {e.ref}: {e.summary}</li>
                        ))}
                      </ul>
                    </details>
                  </article>
                ))}
              </div>
            </div>
          </section>
          </div>
        )}

        {allowed("analysts") && activeTab === "analysts" && (
          <div id="panel-analysts" role="region" aria-labelledby="tab-analysts" className="sg-tab-panel">
          <section className="sg-glass sg-card sg-rise" style={{ "--i": 7 } as React.CSSProperties}>
            <div className="sg-card__head">
              <div>
                <h3 className="sg-card__title">امتیاز تحلیلگران</h3>
                <p className="sg-card__sub">شفاف و قابل بازتولید: نرخ برد، Brier و Elo</p>
              </div>
              <span className="sg-badge sg-badge--success"><span className="sg-dot" />شفافیت روش</span>
            </div>
            <div className="sg-table-wrap">
              <table className="sg-table">
                <thead>
                  <tr>
                    <th>تحلیلگر / کانال</th>
                    <th>ادعاهای حل‌شده</th>
                    <th>نرخ برد</th>
                    <th>Brier</th>
                    <th>Elo</th>
                    <th>وضعیت</th>
                  </tr>
                </thead>
                <tbody>
                  {analysts.length === 0 && (
                    <tr>
                      <td colSpan={6} className="sg-muted">هنوز ادعایی ثبت و حل نشده است.</td>
                    </tr>
                  )}
                  {analysts.map((a) => (
                    <tr key={a.analyst_id}>
                      <td style={{ fontWeight: 600 }}>{a.analyst_id}</td>
                      <td className="sg-mono">{faNum.format(a.resolved)}</td>
                      <td className="sg-mono">{faPct.format(a.hit_rate)}</td>
                      <td className="sg-mono">{a.brier === null ? "—" : faNum.format(Math.round(a.brier * 1000) / 1000)}</td>
                      <td className="sg-mono">{faNum.format(Math.round(a.elo))}</td>
                      <td>
                        <span className={`sg-badge ${a.hit_rate >= 0.55 ? "sg-badge--success" : a.hit_rate >= 0.45 ? "sg-badge--info" : "sg-badge--warning"}`}>
                          <span className="sg-dot" />
                          {a.hit_rate >= 0.55 ? "قابل اتکا" : a.hit_rate >= 0.45 ? "خنثی" : "نیازمند پایش"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          </div>
        )}

        {allowed("risk") && activeTab === "risk" && (
          <div id="panel-risk" role="region" aria-labelledby="tab-risk" className="sg-tab-panel">
            <div className="sg-glass sg-card sg-rise" style={{ "--i": 8 } as React.CSSProperties}>
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">کنترل ریسک</h3>
                  <p className="sg-card__sub">قانون سخت در risk engine، نه پرامپت LLM</p>
                </div>
                <div className="sg-tile" aria-hidden="true"><Icon name="shield" /></div>
              </div>
              <dl className="sg-kv" style={{ marginBottom: "var(--space-4)" }}>
                <dt>سرمایه تخصیص‌یافته</dt>
                <dd>{faPrice.format(risk.allocated_capital)} واحد</dd>
                <dt>سقف ضرر ماهانه</dt>
                <dd>{faNum.format(risk.max_monthly_loss_pct)}٪ ({faPrice.format(risk.monthly_loss_limit ?? risk.allocated_capital * risk.max_monthly_loss_pct / 100)} واحد)</dd>
                <dt>مصرف سقف</dt>
                <dd>{faPct.format(Math.min(1, Math.abs(Math.min(0, risk.month_realized_pnl)) / (risk.monthly_loss_limit ?? 1)))}</dd>
                <dt>وضعیت</dt>
                <dd>
                  <span className={`sg-badge ${halted ? "sg-badge--danger" : "sg-badge--success"}`}>
                    <span className="sg-dot" />
                    {halted ? "متوقف (halted)" : "فعال"}
                  </span>
                </dd>
              </dl>
              {isManager(config?.user) ? (
                <button type="button" className={`sg-btn ${risk.kill_switch ? "sg-btn--glass" : "sg-btn--danger"}`} onClick={() => void toggleKill()} disabled={busy}>
                  {risk.kill_switch ? "آزادسازی kill-switch" : "فعال‌سازی kill-switch"}
                </button>
              ) : (
                <span className="sg-badge sg-badge--info">کنترل kill-switch فقط برای تحلیلگر و ادمین</span>
              )}
              <p className="sg-small" style={{ marginTop: "var(--space-3)" }}>
                فعال‌سازی/آزادسازی فقط برای تحلیلگر و ادمین اصلی؛ در حالت متوقف هیچ سفارشی پذیرفته نمی‌شود.
              </p>
            </div>
          </div>
        )}

        {allowed("journal") && activeTab === "journal" && (
          <div id="panel-journal" role="region" aria-labelledby="tab-journal" className="sg-tab-panel">
            <div className="sg-glass sg-card sg-rise" style={{ "--i": 9 } as React.CSSProperties}>
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">ژورنال تصمیم</h3>
                  <p className="sg-card__sub">ثبت دلیل تصمیم‌ها و بازخورد</p>
                </div>
                <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(journal.length)} یادداشت</span>
              </div>
              <div style={{ display: "flex", gap: "var(--space-2)" }}>
                <input
                  className="sg-input"
                  placeholder="یادداشت جدید…"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") void submitNote();
                  }}
                  aria-label="یادداشت ژورنال"
                />
                <button type="button" className="sg-btn sg-btn--primary" onClick={() => void submitNote()} disabled={!note.trim()}>
                  ثبت
                </button>
              </div>
              <ul style={{ listStyle: "none", padding: 0, margin: "var(--space-4) 0 0", display: "grid", gap: "var(--space-3)" }}>
                {journal.map((j) => (
                  <li key={j.id} style={{ padding: "var(--space-3)", borderRadius: "var(--radius-sm)", background: "var(--surface-2)", border: "1px solid var(--border)" }}>
                    <p style={{ margin: 0, fontSize: "var(--text-sm)" }}>{j.body}</p>
                    <p className="sg-small" style={{ margin: "4px 0 0" }}>
                      {new Date(j.ts).toLocaleDateString("fa-IR")} · {new Date(j.ts).toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" })}
                    </p>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {allowed("crawler") && activeTab === "crawler" && (
          <div id="panel-crawler" role="region" aria-labelledby="tab-crawler" className="sg-tab-panel">
          <section className="sg-rise" style={{ "--i": 10 } as React.CSSProperties}>
            <div className="sg-glass sg-card" style={{ marginBottom: "var(--space-5)" }}>
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">مدیریت داده کرالر</h3>
                  <p className="sg-card__sub">گروه‌های داده و پگ‌ها؛ پسیو برای تحویل/به‌روزرسانی و اکتیو برای استریم قیمت لحظه‌ای</p>
                </div>
                <span className={`sg-badge ${crawlerModeClass[crawlerStatus.mode] || "sg-badge--info"}`}>
                  <span className="sg-dot" />
                  {crawlerModeLabel[crawlerStatus.mode] || crawlerStatus.mode}
                </span>
              </div>
              <div className="sg-stat-grid">
                <div className="sg-stat">
                  <span className="sg-stat__label">گروه‌ها</span>
                  <strong className="sg-stat__value">{faNum.format(groups.length)}</strong>
                </div>
                <div className="sg-stat">
                  <span className="sg-stat__label">پگ‌ها</span>
                  <strong className="sg-stat__value">{faNum.format(pegs.length)}</strong>
                </div>
                <div className="sg-stat">
                  <span className="sg-stat__label">رکورد ذخیره‌شده</span>
                  <strong className="sg-stat__value">{formatCount(crawlerStatus.records)}</strong>
                </div>
                <div className="sg-stat">
                  <span className="sg-stat__label">استریم‌های فعال</span>
                  <strong className="sg-stat__value">{faNum.format(crawlerStatus.active_streams.length)}</strong>
                </div>
                <div className="sg-stat">
                  <span className="sg-stat__label">آخرین همگام‌سازی</span>
                  <strong className="sg-stat__value sg-stat__value--sm">{formatDateTime(crawlerStatus.last_sync_at)}</strong>
                </div>
              </div>
              <div style={{ display: "flex", gap: "var(--space-3)", flexWrap: "wrap", alignItems: "center", marginTop: "var(--space-4)" }}>
                <button type="button" className="sg-btn sg-btn--primary" onClick={() => void syncAllCrawler()} disabled={crawlerBusy !== null}>
                  {crawlerBusy === "all" ? "در حال همگام‌سازی…" : "همگام‌سازی همه پگ‌های پسیو"}
                </button>
                <span className="sg-small">
                  {crawlerStatus.configured ? `CRAWLER_API_URL تنظیم شده` : "CRAWLER_API_URL تنظیم نشده؛ در حالت شبیه‌ساز/آفلاین"} · {" "}
                  {crawlerStatus.reachable === null ? "وضعیت اتصال نامشخص" : crawlerStatus.reachable ? "کرالر در دسترس" : "کرالر در دسترس نیست"}
                </span>
              </div>
            </div>
  
            <div className="sg-glass sg-card" style={{ marginBottom: "var(--space-5)" }}>
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">گروه‌های داده</h3>
                  <p className="sg-card__sub">شبکه‌های اجتماعی، تحلیلگران، احساسات، قیمت و دسته‌های سفارشی</p>
                </div>
                <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(groups.length)} گروه</span>
              </div>
              <div className="sg-table-wrap">
                <table className="sg-table">
                  <thead>
                    <tr>
                      <th>گروه</th>
                      <th>دسته</th>
                      <th>پلتفرم</th>
                      <th>حالت</th>
                      <th>پگ‌ها</th>
                      <th>رکورد</th>
                      <th>آخرین تحویل</th>
                      <th>وضعیت</th>
                    </tr>
                  </thead>
                  <tbody>
                    {groups.map((g) => {
                      const groupPegs = pegs.filter((p) => p.group_id === g.id);
                      return (
                        <tr key={g.id}>
                          <td>
                            <div style={{ fontWeight: 600 }}>{g.name}</div>
                            <div className="sg-small sg-mono">{g.id}</div>
                          </td>
                          <td><span className="sg-badge sg-badge--info">{categoryLabel[g.category] || g.category}</span></td>
                          <td className="sg-mono">{g.platform || "—"}</td>
                          <td>
                            <span className={`sg-badge ${g.mode === "active" ? "sg-badge--warning" : "sg-badge--success"}`}>
                              <span className="sg-dot" />{modeLabel[g.mode] || g.mode}
                            </span>
                          </td>
                          <td className="sg-mono">{faNum.format(groupPegs.length)}</td>
                          <td className="sg-mono">{formatCount(g.record_count)}</td>
                          <td className="sg-small">{formatDateTime(g.last_delivery_at)}</td>
                          <td>
                            <span className={`sg-badge ${g.enabled ? "sg-badge--success" : "sg-badge--warning"}`}>
                              <span className="sg-dot" />{g.enabled ? "فعال" : "غیرفعال"}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <form className="sg-form-row" onSubmit={submitGroup}>
                <input className="sg-input" placeholder="نام گروه جدید (مثلاً کانال‌های اقتصادی)" value={groupName} onChange={(e) => setGroupName(e.target.value)} aria-label="نام گروه" required />
                <input className="sg-input" placeholder="پلتفرم (telegram, x, …)" value={groupPlatform} onChange={(e) => setGroupPlatform(e.target.value)} aria-label="پلتفرم گروه" />
                <select className="sg-input" value={groupCategory} onChange={(e) => setGroupCategory(e.target.value)} aria-label="دسته گروه">
                  <option value="social">شبکه اجتماعی</option>
                  <option value="analyst">تحلیلگر</option>
                  <option value="sentiment">احساسات</option>
                  <option value="price">قیمت</option>
                  <option value="macro">کلان</option>
                  <option value="other">سایر</option>
                </select>
                <select className="sg-input" value={groupMode} onChange={(e) => setGroupMode(e.target.value as CrawlerMode)} aria-label="حالت گروه">
                  <option value="passive">پسیو (تحویل/همگام‌سازی)</option>
                  <option value="active">اکتیو (استریم لحظه‌ای)</option>
                </select>
                <button type="submit" className="sg-btn sg-btn--primary" disabled={crawlerBusy !== null || !groupName.trim()}>
                  افزودن گروه
                </button>
              </form>
            </div>
  
            <div className="sg-glass sg-card">
              <div className="sg-card__head">
                <div>
                  <h3 className="sg-card__title">پگ‌ها و جریان‌های داده</h3>
                  <p className="sg-card__sub">هر پگ یک زیرجریان داده است؛ حالت اختصاصی می‌تواند حالت گروه را بازنویسی کند</p>
                </div>
                <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(pegs.length)} پگ</span>
              </div>
              <div className="sg-table-wrap">
                <table className="sg-table">
                  <thead>
                    <tr>
                      <th>پگ</th>
                      <th>گروه</th>
                      <th>نوع</th>
                      <th>حالت مؤثر</th>
                      <th>رکورد</th>
                      <th>آخرین قیمت / وضعیت</th>
                      <th>عملیات</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pegs.map((p) => {
                      const isActive = p.effective_mode === "active";
                      const streaming = crawlerStatus.active_streams.includes(p.id) || p.status === "streaming";
                      const tick = ticks[p.id]?.[0];
                      const tickPrice = tick && typeof tick.payload.price === "number" ? faDecimal.format(tick.payload.price) : null;
                      return (
                        <tr key={p.id}>
                          <td>
                            <div style={{ fontWeight: 600 }}>{p.name}</div>
                            <div className="sg-small sg-mono">{p.id}{p.target ? ` → ${p.target}` : ""}</div>
                          </td>
                          <td className="sg-mono sg-small">{p.group_id}</td>
                          <td className="sg-mono sg-small">{p.kind}</td>
                          <td>
                            <span className={`sg-badge ${isActive ? "sg-badge--warning" : "sg-badge--success"}`}>
                              <span className="sg-dot" />{modeLabel[p.effective_mode] || p.effective_mode}
                              {p.mode ? " (اختصاصی)" : ""}
                            </span>
                          </td>
                          <td className="sg-mono">{formatCount(p.record_count)}</td>
                          <td>
                            {tickPrice ? (
                              <span className="sg-mono" style={{ fontWeight: 600 }}>{tickPrice}</span>
                            ) : (
                              <span className={`sg-badge ${p.status === "error" ? "sg-badge--danger" : p.status === "streaming" ? "sg-badge--success" : "sg-badge--info"}`}>
                                <span className="sg-dot" />{p.status}
                              </span>
                            )}
                          </td>
                          <td>
                            <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
                              {isActive ? (
                                streaming ? (
                                  <button type="button" className="sg-btn sg-btn--glass sg-btn--sm" onClick={() => void stopStream(p.id)} disabled={crawlerBusy !== null}>
                                    توقف استریم
                                  </button>
                                ) : (
                                  <button type="button" className="sg-btn sg-btn--primary sg-btn--sm" onClick={() => void startStream(p.id)} disabled={crawlerBusy !== null || !p.enabled}>
                                    شروع استریم
                                  </button>
                                )
                              ) : (
                                <button type="button" className="sg-btn sg-btn--primary sg-btn--sm" onClick={() => void syncPeg(p.id)} disabled={crawlerBusy !== null || !p.enabled}>
                                  {crawlerBusy === p.id ? "…" : "همگام‌سازی"}
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <form className="sg-form-row" onSubmit={submitPeg}>
                <select className="sg-input" value={pegGroup} onChange={(e) => setPegGroup(e.target.value)} aria-label="گروه پگ">
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>{g.name}</option>
                  ))}
                </select>
                <input className="sg-input" placeholder="نام پگ جدید" value={pegName} onChange={(e) => setPegName(e.target.value)} aria-label="نام پگ" required />
                <input className="sg-input" placeholder="نوع (channel, comments, stream…)" value={pegKind} onChange={(e) => setPegKind(e.target.value)} aria-label="نوع پگ" />
                <input className="sg-input" placeholder="هدف (مثلاً کانال یا نماد)" value={pegTarget} onChange={(e) => setPegTarget(e.target.value)} aria-label="هدف پگ" />
                <select className="sg-input" value={pegMode} onChange={(e) => setPegMode(e.target.value as "" | CrawlerMode)} aria-label="حالت پگ">
                  <option value="">ارث‌بری از گروه</option>
                  <option value="passive">پسیو</option>
                  <option value="active">اکتیو</option>
                </select>
                <button type="submit" className="sg-btn sg-btn--primary" disabled={crawlerBusy !== null || !pegName.trim()}>
                  افزودن پگ
                </button>
              </form>
            </div>
          </section>
          </div>
        )}

        {allowed("analysis") && activeTab === "analysis" && (
          <div id="panel-analysis" role="region" aria-labelledby="tab-analysis" className="sg-tab-panel" style={{ display: "grid", gap: "var(--space-4)" }}>
          {config?.user && <DatasetsCard user={config.user} onChange={setDatasets} />}
          <section className="sg-glass sg-card sg-rise" style={{ "--i": 11 } as React.CSSProperties}>
            <div className="sg-card__head">
              <div>
                <h3 className="sg-card__title">مدیریت تسک‌های تحلیل</h3>
                <p className="sg-card__sub">تسک‌های سنگین مثل تحلیل احساس روی ۱۰۰ میلیون کامنت؛ وضعیت، پیشرفت و کنترل اجرا</p>
              </div>
              <span className="sg-badge sg-badge--info">
                <span className="sg-dot" />{faNum.format(tasks.length)} تسک · {faNum.format(tasks.filter((t) => t.status === "running").length)} در حال اجرا
              </span>
            </div>
  
            <form className="sg-form-row" onSubmit={submitTask}>
              <input className="sg-input" style={{ flex: "2 1 260px" }} placeholder="نام تسک" value={taskName} onChange={(e) => setTaskName(e.target.value)} aria-label="نام تسک" required />
              <select className="sg-input" value={taskKind} onChange={(e) => setTaskKind(e.target.value as AnalysisTaskKind)} aria-label="نوع تحلیل">
                <option value="sentiment">تحلیل احساس</option>
                <option value="claim_extraction">استخراج ادعا</option>
                <option value="entity_extraction">استخراج موجودیت</option>
                <option value="aggregation">تجمیع داده</option>
                <option value="custom">سفارشی</option>
              </select>
              {groups.length > 0 && (
                <select className="sg-input" value={taskGroup} onChange={(e) => setTaskGroup(e.target.value)} aria-label="گروه داده">
                  <option value="">بدون گروه</option>
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>{g.name}</option>
                  ))}
                </select>
              )}
              {datasets.length > 0 && (
                <select className="sg-input" value={taskDataset} onChange={(e) => setTaskDataset(e.target.value)} aria-label="مجموعه داده ورودی">
                  <option value="">بدون داده ورودی</option>
                  {datasets.map((d) => (
                    <option key={d.id} value={d.id}>{d.name} ({faNum.format(d.rows_count)} ردیف)</option>
                  ))}
                </select>
              )}
              <input className="sg-input" inputMode="numeric" placeholder="تعداد کل آیتم‌ها" value={taskTotal} onChange={(e) => setTaskTotal(e.target.value.replace(/[^0-9]/g, ""))} aria-label="تعداد کل آیتم‌ها" />
              <input className="sg-input" placeholder="واحد (متن کامنت، پیام…)" value={taskUnit} onChange={(e) => setTaskUnit(e.target.value)} aria-label="واحد آیتم" />
              <button type="submit" className="sg-btn sg-btn--primary" disabled={taskBusy !== null || !taskName.trim()}>
                {taskBusy === "create" ? "در حال ایجاد…" : "ایجاد تسک"}
              </button>
            </form>
            {taskError && <p className="sg-small" style={{ color: "var(--danger)", marginTop: "var(--space-2)" }}>{taskError}</p>}
  
            <div className="sg-task-list" style={{ marginTop: "var(--space-5)" }}>
              {tasks.length === 0 && <p className="sg-muted">هنوز تسکی ثبت نشده است.</p>}
              {tasks.map((t) => {
                const group = groups.find((g) => g.id === t.group_id);
                const result = t.result as Record<string, unknown> | null;
                return (
                  <article key={t.id} className="sg-task">
                    <div className="sg-task__head">
                      <div>
                        <h4 className="sg-task__title">{t.name}</h4>
                        <p className="sg-small" style={{ margin: "4px 0 0" }}>
                          {taskKindLabel[t.kind] || t.kind}
                          {group ? ` · ${group.name}` : ""} · شناسه <span className="sg-mono">{t.id}</span>
                        </p>
                      </div>
                      <span className={`sg-badge ${taskStatusClass[t.status] || "sg-badge--info"}`}>
                        <span className="sg-dot" />{taskStatusLabel[t.status] || t.status}
                      </span>
                    </div>
                    <div className="sg-progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(t.progress)} aria-label={`پیشرفت ${t.name}`}>
                      <div className="sg-progress__bar" style={{ width: `${Math.min(100, Math.max(0, t.progress))}%` }} />
                    </div>
                    <div className="sg-task__meta">
                      <span className="sg-mono">{faDecimal.format(t.progress)}٪</span>
                      <span>{formatCount(t.processed_items)} از {formatCount(t.total_items)} {t.unit}</span>
                      <span>دسته {faNum.format(t.batch_size)}تایی</span>
                      {t.started_at && <span>شروع: {formatDateTime(t.started_at)}</span>}
                      {t.finished_at && <span>پایان: {formatDateTime(t.finished_at)}</span>}
                    </div>
                    {t.error && <p className="sg-small" style={{ color: "var(--danger)", margin: "var(--space-2) 0 0" }}>{t.error}</p>}
                    {result && (
                      <div className="sg-task__result">
                        {typeof result.positive === "number" && (
                          <>
                            <span>مثبت: <strong>{faNum.format(result.positive)}</strong></span>
                            <span>منفی: <strong>{faNum.format(Number(result.negative ?? 0))}</strong></span>
                            <span>خنثی: <strong>{faNum.format(Number(result.neutral ?? 0))}</strong></span>
                            <span>سوگیری: <strong>{faDecimal.format(Number(result.bias ?? 0))}</strong></span>
                          </>
                        )}
                        {typeof result.sample_size === "number" && <span>نمونه تحلیل‌شده: {faNum.format(result.sample_size)}</span>}
                        {typeof result.analyzer === "string" && <span className="sg-mono">{result.analyzer}</span>}
                        {result.simulated === true && <span className="sg-badge sg-badge--info">شبیه‌سازی</span>}
                      </div>
                    )}
                    <div className="sg-task__actions">
                      {t.status === "queued" && (
                        <button type="button" className="sg-btn sg-btn--primary sg-btn--sm" onClick={() => void handleTaskAction(t.id, "start")} disabled={taskBusy !== null}>شروع</button>
                      )}
                      {t.status === "running" && (
                        <button type="button" className="sg-btn sg-btn--glass sg-btn--sm" onClick={() => void handleTaskAction(t.id, "pause")} disabled={taskBusy !== null}>توقف موقت</button>
                      )}
                      {t.status === "paused" && (
                        <button type="button" className="sg-btn sg-btn--primary sg-btn--sm" onClick={() => void handleTaskAction(t.id, "resume")} disabled={taskBusy !== null}>ادامه</button>
                      )}
                      {(t.status === "queued" || t.status === "running" || t.status === "paused") && (
                        <button type="button" className="sg-btn sg-btn--danger sg-btn--sm" onClick={() => void handleTaskAction(t.id, "cancel")} disabled={taskBusy !== null}>لغو</button>
                      )}
                      {(t.status === "failed" || t.status === "cancelled") && (
                        <button type="button" className="sg-btn sg-btn--primary sg-btn--sm" onClick={() => void handleTaskAction(t.id, "retry")} disabled={taskBusy !== null}>اجرای مجدد</button>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
          </div>
        )}


        {allowed("plans") && activeTab === "plans" && config?.user && (
          <div id="panel-plans" role="region" aria-labelledby="tab-plans" className="sg-tab-panel" style={{ display: "grid", gap: "var(--space-4)" }}>
            <PlansPanel user={config.user} paymentSandbox={Boolean(config.payment_sandbox)} />
          </div>
        )}

        {allowed("feed") && activeTab === "feed" && config?.user && (
          <div id="panel-feed" role="region" aria-labelledby="tab-feed" className="sg-tab-panel" style={{ display: "grid", gap: "var(--space-4)" }}>
            <FeedPanel user={config.user} />
          </div>
        )}

        {allowed("sources") && activeTab === "sources" && config?.user && (
          <div id="panel-sources" role="region" aria-labelledby="tab-sources" className="sg-tab-panel" style={{ display: "grid", gap: "var(--space-4)" }}>
            <SourcesPanel user={config.user} xOAuth={Boolean(config.x_oauth)} />
          </div>
        )}

        {allowed("admin") && activeTab === "admin" && config?.user && (
          <div id="panel-admin" role="region" aria-labelledby="tab-admin" className="sg-tab-panel" style={{ display: "grid", gap: "var(--space-4)" }}>
            <AdminPanel user={config.user} />
          </div>
        )}

        {allowed("settings") && activeTab === "settings" && config?.user && (
          <div id="panel-settings" role="region" aria-labelledby="tab-settings" className="sg-tab-panel" style={{ display: "grid", gap: "var(--space-4)" }}>
            <SettingsPanel user={config.user} onSaved={() => void load()} />
          </div>
        )}

        <footer className="sg-small" style={{ textAlign: "center", paddingBlock: "var(--space-4)" }}>
          TradeForce · ابزار خصوصی · {loading ? "در حال همگام‌سازی…" : demoMode ? "داده نمایشی" : "داده زنده"}
        </footer>
      </main>
    </div>
  );
}

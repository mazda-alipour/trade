"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { CandleChart } from "@/components/CandleChart";
import { ThemeToggle } from "@/components/ThemeToggle";
import {
  api,
  DEMO_ANALYSTS,
  DEMO_ASSETS,
  DEMO_JOURNAL,
  DEMO_RISK,
  DEMO_SIGNALS,
  demoCandles,
  setToken,
  type AnalystScore,
  type Asset,
  type Candle,
  type JournalEntry,
  type RiskState,
  type SignalCard,
} from "@/lib/api";

const faNum = new Intl.NumberFormat("fa-IR");
const faPct = new Intl.NumberFormat("fa-IR", { style: "percent", maximumFractionDigits: 1 });
const faPrice = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 0 });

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
    default:
      return (
        <svg {...common}>
          <path d="M12 3v18M5 10l7-7 7 7" />
        </svg>
      );
  }
}

export default function HomePage() {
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
  const [loading, setLoading] = useState(true);
  const [logCheck, setLogCheck] = useState<{ valid: boolean; entries: number } | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setNeedsToken(false);
    try {
      const [a, s, an, r, j] = await Promise.all([
        api.assets(),
        api.signals(),
        api.analysts(),
        api.risk(),
        api.journal(),
      ]);
      setAssets(a);
      setSignals(s);
      setAnalysts(an);
      setRisk(r);
      setJournal(j);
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
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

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

  return (
    <>
      <aside className="sg-sidebar sg-glass" aria-label="ناوبری">
        <div className="sg-brand">
          <div className="sg-tile" aria-hidden="true">
            <Icon name="spark" />
          </div>
          <div>
            <div className="sg-brand__name">TradeForce</div>
            <div className="sg-brand__sub">ابزار خصوصی تحلیل بازار</div>
          </div>
        </div>

        <nav className="sg-nav">
          <a href="#overview" aria-current="page">
            <span className="sg-tile" aria-hidden="true"><Icon name="grid" /></span>
            نمای کلی
          </a>
          <a href="#signals">
            <span className="sg-tile" aria-hidden="true"><Icon name="spark" /></span>
            سیگنال‌ها
          </a>
          <a href="#analysts">
            <span className="sg-tile" aria-hidden="true"><Icon name="users" /></span>
            تحلیلگران
          </a>
          <a href="#risk">
            <span className="sg-tile" aria-hidden="true"><Icon name="shield" /></span>
            ریسک و kill-switch
          </a>
          <a href="#journal">
            <span className="sg-tile" aria-hidden="true"><Icon name="book" /></span>
            ژورنال
          </a>
        </nav>

        <div className="sg-sidebar__foot" style={{ marginTop: "auto", display: "grid", gap: "var(--space-3)" }}>
          <div className="sg-badge sg-badge--info" style={{ width: "fit-content" }}>
            <span className="sg-dot" />
            {demoMode ? "حالت نمایشی" : "متصل به API"}
          </div>
          <p className="sg-small" style={{ margin: 0 }}>
            هیچ سیگنالی بدون شواهد و شرط ابطال منتشر نمی‌شود.
          </p>
        </div>
      </aside>

      <main className="sg-main">
        <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-3)" }}>
          <div>
            <p className="sg-small" style={{ margin: 0 }}>داشبورد market-agnostic</p>
            <h1 style={{ margin: 0, fontSize: "var(--text-xl)", fontWeight: 700 }}>نمای کلی بازار</h1>
          </div>
          <ThemeToggle />
        </header>

        {needsToken && (
          <div className="sg-glass sg-card" style={{ display: "flex", gap: "var(--space-3)", alignItems: "center", flexWrap: "wrap" }}>
            <span className="sg-badge sg-badge--warning"><span className="sg-dot" />توکن API لازم است</span>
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

        <section id="overview" className="sg-grid-2 sg-rise" style={{ "--i": 0 } as React.CSSProperties}>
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

        <section className="sg-grid-2">
          <div id="signals" className="sg-glass sg-card sg-rise" style={{ "--i": 5 } as React.CSSProperties}>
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

        <section id="analysts" className="sg-glass sg-card sg-rise" style={{ "--i": 7 } as React.CSSProperties}>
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

        <section className="sg-grid-2">
          <div id="risk" className="sg-glass sg-card sg-rise" style={{ "--i": 8 } as React.CSSProperties}>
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
            <button type="button" className={`sg-btn ${risk.kill_switch ? "sg-btn--glass" : "sg-btn--danger"}`} onClick={() => void toggleKill()} disabled={busy}>
              {risk.kill_switch ? "آزادسازی kill-switch" : "فعال‌سازی kill-switch"}
            </button>
            <p className="sg-small" style={{ marginTop: "var(--space-3)" }}>
              فعال‌سازی/آزادسازی فقط با توکن مالک؛ در حالت متوقف هیچ سفارشی پذیرفته نمی‌شود.
            </p>
          </div>

          <div id="journal" className="sg-glass sg-card sg-rise" style={{ "--i": 9 } as React.CSSProperties}>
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
        </section>

        <footer className="sg-small" style={{ textAlign: "center", paddingBlock: "var(--space-4)" }}>
          TradeForce · ابزار خصوصی · {loading ? "در حال همگام‌سازی…" : demoMode ? "داده نمایشی" : "داده زنده"}
        </footer>
      </main>
    </>
  );
}

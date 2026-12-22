"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  type AnalysisSource,
  type AuthUserRow,
  type DatasetItem,
  type AppSettings,
  type FeedPost,
  type OrderItem,
  type PermissionMatrix,
  type PlanItem,
  type PlanPayload,
} from "@/lib/api";
import { isManager, ROLE_LABELS, type AuthUser } from "@/lib/auth";

const faNum = new Intl.NumberFormat("fa-IR");
const faPrice = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 0 });

function errorText(error: unknown): string {
  const message = error instanceof Error ? error.message : "";
  if (message === "UNAUTHORIZED") return "نشست منقضی شده است؛ دوباره وارد شوید.";
  if (message === "API 403") return "دسترسی این بخش برای نقش شما فعال نیست.";
  return message || "خطای نامشخص";
}

function formatDate(value: string): string {
  try {
    return new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
  } catch {
    return value;
  }
}

const PLAN_KIND_LABEL: Record<string, string> = {
  investment: "سرمایه‌گذاری",
  training: "آموزش",
  signal: "سیگنال",
  other: "سایر",
};

const PROVIDER_LABEL: Record<string, string> = {
  telegram: "تلگرام",
  x: "ایکس (توییتر)",
  instagram: "اینستاگرام",
  youtube: "یوتیوب",
  linkedin: "لینکدین",
  website: "وب‌سایت",
  other: "سایر",
};

const SECTION_LABEL: Record<string, string> = {
  overview: "نمای کلی",
  signals: "سیگنال‌ها",
  analysts: "تحلیلگران",
  risk: "ریسک و kill-switch",
  journal: "ژورنال",
  analysis: "تسک‌های تحلیل",
  plans: "پلن‌ها",
  feed: "توییت‌ها و وبلاگ",
  sources: "منابع تحلیل",
  crawler: "داده کرالر",
  admin: "مدیریت دسترسی",
};

// ---------- Plans ----------

const emptyPlan: PlanPayload = {
  title: "",
  kind: "investment",
  summary: "",
  description: "",
  price: 0,
  duration: "",
  contact_url: "",
  published: true,
};

export function PlansPanel({ user, paymentSandbox }: { user: AuthUser; paymentSandbox: boolean }) {
  const manage = isManager(user);
  const [plans, setPlans] = useState<PlanItem[]>([]);
  const [orders, setOrders] = useState<OrderItem[]>([]);
  const [form, setForm] = useState<PlanPayload>(emptyPlan);
  const [busy, setBusy] = useState(false);
  const [buying, setBuying] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState<{ kind: "success" | "failed"; text: string } | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const [list, orderList] = await Promise.all([
        api.plans(),
        manage ? Promise.resolve<OrderItem[]>([]) : api.orders().catch(() => []),
      ]);
      setPlans(list);
      setOrders(orderList);
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, [manage]);

  useEffect(() => {
    void load();
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const payment = params.get("payment");
      if (payment === "success") setNotice({ kind: "success", text: "پرداخت با موفقیت انجام شد و پلن برای شما فعال شد." });
      else if (payment === "failed") setNotice({ kind: "failed", text: "پرداخت ناموفق یا لغو شد؛ مبلغی از حساب شما کسر نشده است." });
      if (payment) window.history.replaceState({}, "", window.location.pathname);
    }
  }, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.title.trim()) return;
    setBusy(true);
    setError("");
    try {
      await api.createPlan(form);
      setForm(emptyPlan);
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function togglePublish(plan: PlanItem) {
    try {
      await api.updatePlan(plan.id, { published: !plan.published });
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function remove(id: string) {
    try {
      await api.deletePlan(id);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function buy(plan: PlanItem) {
    setBuying(plan.id);
    setError("");
    setNotice(null);
    try {
      const result = await api.checkoutPlan(plan.id);
      if (result.payment_url) {
        window.location.href = result.payment_url;
        return;
      }
      setNotice({
        kind: "success",
        text: result.free ? "پلن رایگان برای شما فعال شد." : "این پلن قبلاً برای شما فعال شده است.",
      });
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBuying("");
    }
  }

  const planTitle = (id: string) => plans.find((plan) => plan.id === id)?.title || id;
  const orderStatus: Record<string, string> = { paid: "پرداخت‌شده", pending: "در انتظار پرداخت", failed: "ناموفق", canceled: "لغوشده" };

  return (
    <>
      {notice && (
        <section className={`sg-glass sg-card`} role="status" style={{ borderColor: notice.kind === "success" ? "var(--brand-1)" : "var(--danger)" }}>
          <p className="sg-small" style={{ margin: 0, color: notice.kind === "success" ? "var(--brand-1)" : "var(--danger)" }}>{notice.text}</p>
        </section>
      )}
      {!manage && paymentSandbox && (
        <p className="sg-small sg-muted" style={{ margin: 0 }}>
          درگاه پرداخت در حالت آزمایشی زرین‌پال (سندباکس) است؛ برای دریافت واقعی، شناسه پذیرنده در تنظیمات سرور ثبت شود.
        </p>
      )}

      {manage && (
        <section className="sg-glass sg-card sg-rise">
          <div className="sg-card__head">
            <div>
              <h3 className="sg-card__title">ساخت پلن جدید</h3>
              <p className="sg-card__sub">پلن سرمایه‌گذاری، سیگنال یا آموزش برای فروش به مصرف‌کننده‌ها</p>
            </div>
            <span className="sg-badge sg-badge--info"><span className="sg-dot" />نقش: {ROLE_LABELS[user.role]}</span>
          </div>
          <form className="sg-form-row" onSubmit={submit}>
            <input className="sg-input" style={{ flex: "2 1 220px" }} placeholder="عنوان پلن" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required aria-label="عنوان پلن" />
            <select className="sg-input" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as PlanPayload["kind"] })} aria-label="نوع پلن">
              {Object.entries(PLAN_KIND_LABEL).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            <input className="sg-input" style={{ flex: "1 1 140px" }} inputMode="numeric" placeholder="قیمت (تومان)" value={form.price ? String(form.price) : ""} onChange={(e) => setForm({ ...form, price: Number(e.target.value.replace(/[^0-9]/g, "")) || 0 })} aria-label="قیمت" />
            <input className="sg-input" style={{ flex: "1 1 140px" }} placeholder="مدت (مثلاً ۳ ماهه)" value={form.duration} onChange={(e) => setForm({ ...form, duration: e.target.value })} aria-label="مدت پلن" />
            <input className="sg-input" style={{ flex: "2 1 220px" }} placeholder="خلاصه پلن" value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })} aria-label="خلاصه پلن" />
            <input className="sg-input" style={{ flex: "2 1 220px" }} dir="ltr" placeholder="لینک پشتیبانی/شروع (پس از خرید نمایش داده می‌شود)" value={form.contact_url} onChange={(e) => setForm({ ...form, contact_url: e.target.value })} aria-label="لینک پشتیبانی" />
            <textarea className="sg-input" style={{ flex: "1 1 100%", minHeight: 80 }} placeholder="توضیحات کامل پلن (فقط برای خریداران نمایش داده می‌شود)" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} aria-label="توضیحات پلن" />
            <label className="sg-small" style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
              <input type="checkbox" checked={form.published} onChange={(e) => setForm({ ...form, published: e.target.checked })} />
              انتشار برای مصرف‌کننده‌ها
            </label>
            <button type="submit" className="sg-btn sg-btn--primary" disabled={busy || !form.title.trim()}>
              {busy ? "در حال ذخیره…" : "ایجاد پلن"}
            </button>
          </form>
          {error && <p className="sg-small" style={{ color: "var(--danger)", marginTop: "var(--space-2)" }} role="alert">{error}</p>}
        </section>
      )}

      <section className="sg-glass sg-card sg-rise">
        <div className="sg-card__head">
          <div>
            <h3 className="sg-card__title">پلن‌های قابل ارائه</h3>
            <p className="sg-card__sub">{manage ? "پلن‌های منتشرشده و پیش‌نویس‌های شما" : "پلن‌های منتشرشده تحلیلگران؛ خرید آنلاین با درگاه زرین‌پال"}</p>
          </div>
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(plans.length)} پلن</span>
        </div>
        {!manage && error && <p className="sg-small" style={{ color: "var(--danger)" }} role="alert">{error}</p>}
        {loading && <p className="sg-muted">در حال بارگذاری…</p>}
        {!loading && plans.length === 0 && <p className="sg-muted">هنوز پلنی منتشر نشده است.</p>}
        <div className="sg-grid-2" style={{ marginTop: "var(--space-4)" }}>
          {plans.map((plan) => {
            const own = plan.owner_id === user.id || user.role === "admin";
            const locked = Boolean(plan.locked);
            const purchased = Boolean(plan.purchased);
            return (
              <article key={plan.id} className="sg-glass sg-card sg-card--interactive">
                <div className="sg-card__head">
                  <div>
                    <h4 className="sg-card__title">{plan.title}</h4>
                    <p className="sg-card__sub">{PLAN_KIND_LABEL[plan.kind] || plan.kind}{plan.duration ? ` · ${plan.duration}` : ""}</p>
                  </div>
                  <span className={`sg-badge ${plan.published ? "sg-badge--success" : "sg-badge--warning"}`}>
                    <span className="sg-dot" />{plan.published ? "منتشرشده" : "پیش‌نویس"}
                  </span>
                </div>
                {plan.summary && <p style={{ margin: 0 }}>{plan.summary}</p>}
                {plan.description && <p className="sg-small" style={{ margin: 0, whiteSpace: "pre-line" }}>{plan.description}</p>}
                {locked && (
                  <p className="sg-small sg-muted" style={{ margin: 0 }}>
                    متن کامل و لینک پشتیبانی پس از خرید آنلاین برای شما نمایش داده می‌شود.
                  </p>
                )}
                <div className="sg-task__result">
                  <span>قیمت: <strong>{plan.price > 0 ? `${faPrice.format(plan.price)} تومان` : "رایگان"}</strong></span>
                  {purchased && <span className="sg-badge sg-badge--success"><span className="sg-dot" />خریداری‌شده</span>}
                  {!manage && !own && purchased && plan.contact_url && (
                    <a href={plan.contact_url} target="_blank" rel="noopener noreferrer" className="sg-btn sg-btn--primary sg-btn--sm">
                      شروع / پشتیبانی
                    </a>
                  )}
                  {!manage && !own && !purchased && (
                    <button
                      type="button"
                      className="sg-btn sg-btn--primary sg-btn--sm"
                      disabled={buying === plan.id}
                      onClick={() => void buy(plan)}
                    >
                      {buying === plan.id ? "در حال انتقال به درگاه…" : plan.price > 0 ? "خرید آنلاین" : "دریافت رایگان"}
                    </button>
                  )}
                  {manage && own && plan.contact_url && (
                    <a href={plan.contact_url} target="_blank" rel="noopener noreferrer" className="sg-btn sg-btn--glass sg-btn--sm">
                      لینک پشتیبانی
                    </a>
                  )}
                </div>
                {manage && own && (
                  <div className="sg-task__actions">
                    <button type="button" className="sg-btn sg-btn--glass sg-btn--sm" onClick={() => void togglePublish(plan)}>
                      {plan.published ? "تبدیل به پیش‌نویس" : "انتشار"}
                    </button>
                    <button type="button" className="sg-btn sg-btn--danger sg-btn--sm" onClick={() => void remove(plan.id)}>
                      حذف
                    </button>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      </section>

      {!manage && orders.length > 0 && (
        <section className="sg-glass sg-card sg-rise">
          <div className="sg-card__head">
            <div>
              <h3 className="sg-card__title">خریدهای من</h3>
              <p className="sg-card__sub">وضعیت پرداخت‌ها و کد پیگیری درگاه</p>
            </div>
            <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(orders.length)} سفارش</span>
          </div>
          <div style={{ display: "grid", gap: "var(--space-2)", marginTop: "var(--space-3)" }}>
            {orders.map((order) => (
              <article key={order.id} className="sg-task" style={{ padding: "var(--space-3) var(--space-4)" }}>
                <div className="sg-task__head">
                  <div>
                    <h4 className="sg-task__title">{planTitle(order.plan_id)}</h4>
                    <p className="sg-small" style={{ margin: "4px 0 0" }}>
                      {formatDate(order.created_at)} · {faPrice.format(order.amount_toman)} تومان
                      {order.ref_id ? ` · کد پیگیری: ${order.ref_id}` : ""}
                    </p>
                  </div>
                  <span className={`sg-badge ${order.status === "paid" ? "sg-badge--success" : order.status === "pending" ? "sg-badge--warning" : "sg-badge--danger"}`}>
                    <span className="sg-dot" />{orderStatus[order.status] || order.status}
                  </span>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}
    </>
  );
}

// ---------- Feed + blog authoring ----------

export function FeedPanel({ user }: { user: AuthUser }) {
  const manage = isManager(user);
  const [posts, setPosts] = useState<FeedPost[]>([]);
  const [kind, setKind] = useState<"tweet" | "blog">("tweet");
  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [category, setCategory] = useState("تحلیل");
  const [coverUrl, setCoverUrl] = useState("");
  const [body, setBody] = useState("");
  const [published, setPublished] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      setPosts(await api.posts());
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!body.trim()) return;
    setBusy(true);
    setError("");
    try {
      const created = await api.createPost({
        kind,
        title: kind === "blog" ? title.trim() : "",
        slug: kind === "blog" && slug.trim() ? slug.trim().toLowerCase() : null,
        category: category.trim() || "تحلیل",
        body: body.trim(),
        cover_url: kind === "blog" && coverUrl.trim() ? coverUrl.trim() : null,
        published: kind === "tweet" ? true : published,
      });
      const deliveries = created.deliveries || [];
      const sent = deliveries.filter((d) => d.status === "sent").length;
      const failed = deliveries.filter((d) => d.status === "failed");
      if (deliveries.length === 0) setNotice("");
      else if (failed.length === 0) setNotice(`نوشته ثبت شد و به ${faNum.format(sent)} کانال متصل ارسال شد.`);
      else setNotice(`نوشته ثبت شد؛ ${faNum.format(sent)} ارسال موفق و ${faNum.format(failed.length)} ارسال ناموفق: ${failed.map((d) => `${PROVIDER_LABEL[d.provider] || d.provider} (${d.error || "خطا"})`).join("، ")}`);
      setTitle("");
      setSlug("");
      setCoverUrl("");
      setBody("");
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    try {
      await api.deletePost(id);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <>
      {manage && (
        <section className="sg-glass sg-card sg-rise">
          <div className="sg-card__head">
            <div>
              <h3 className="sg-card__title">نوشتن توییت یا مقاله وبلاگ</h3>
              <p className="sg-card__sub">توییت داخل برنامه نمایش داده می‌شود؛ مقاله منتشرشده در وبلاگ عمومی هم دیده می‌شود</p>
            </div>
            <span className="sg-badge sg-badge--info"><span className="sg-dot" />نقش: {ROLE_LABELS[user.role]}</span>
          </div>
          <form className="sg-form-row" onSubmit={submit}>
            <select className="sg-input" value={kind} onChange={(e) => setKind(e.target.value as "tweet" | "blog")} aria-label="نوع نوشته">
              <option value="tweet">توییت داخلی</option>
              <option value="blog">مقاله وبلاگ</option>
            </select>
            {kind === "blog" && (
              <>
                <input className="sg-input" style={{ flex: "2 1 240px" }} placeholder="عنوان مقاله" value={title} onChange={(e) => setTitle(e.target.value)} required aria-label="عنوان مقاله" />
                <input className="sg-input" style={{ flex: "1 1 180px" }} dir="ltr" placeholder="slug (اختیاری، انگلیسی)" value={slug} onChange={(e) => setSlug(e.target.value)} aria-label="اسلاگ مقاله" />
                <input className="sg-input" style={{ flex: "2 1 240px" }} dir="ltr" placeholder="آدرس تصویر کاور (https://… یا /blog/…)" value={coverUrl} onChange={(e) => setCoverUrl(e.target.value)} aria-label="تصویر کاور مقاله" />
                <input className="sg-input" style={{ flex: "1 1 140px" }} placeholder="دسته‌بندی" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="دسته‌بندی" />
              </>
            )}
            <textarea className="sg-input" style={{ flex: "1 1 100%", minHeight: 110 }} placeholder={kind === "blog" ? "متن مقاله (پاراگراف‌ها را با خط خالی جدا کنید)" : "متن توییت (حداکثر ۱۲۰۰ کاراکتر)"} maxLength={kind === "tweet" ? 1200 : 20000} value={body} onChange={(e) => setBody(e.target.value)} required aria-label="متن نوشته" />
            {kind === "blog" && (
              <label className="sg-small" style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
                <input type="checkbox" checked={published} onChange={(e) => setPublished(e.target.checked)} />
                انتشار در وبلاگ عمومی
              </label>
            )}
            <button type="submit" className="sg-btn sg-btn--primary" disabled={busy || !body.trim() || (kind === "blog" && !title.trim())}>
              {busy ? "در حال ارسال…" : kind === "blog" ? "ذخیره مقاله" : "ارسال توییت"}
            </button>
          </form>
          {error && <p className="sg-small" style={{ color: "var(--danger)", marginTop: "var(--space-2)" }} role="alert">{error}</p>}
          {notice && <p className="sg-small" style={{ color: "var(--brand-1)", marginTop: "var(--space-2)" }} role="status">{notice}</p>}
        </section>
      )}

      <section className="sg-glass sg-card sg-rise">
        <div className="sg-card__head">
          <div>
            <h3 className="sg-card__title">جریان نوشته‌ها</h3>
            <p className="sg-card__sub">توییت‌های داخلی تحلیلگران و مقاله‌های وبلاگ</p>
          </div>
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(posts.length)} نوشته</span>
        </div>
        {!manage && error && <p className="sg-small" style={{ color: "var(--danger)" }} role="alert">{error}</p>}
        {loading && <p className="sg-muted">در حال بارگذاری…</p>}
        {!loading && posts.length === 0 && <p className="sg-muted">هنوز نوشته‌ای ثبت نشده است.</p>}
        <div style={{ display: "grid", gap: "var(--space-3)", marginTop: "var(--space-4)" }}>
          {posts.map((post) => {
            const own = post.owner_id === user.id || user.role === "admin";
            return (
              <article key={post.id} className="sg-task">
                <div className="sg-task__head">
                  <div>
                    <h4 className="sg-task__title">
                      {post.kind === "blog" ? post.title : "توییت"}
                    </h4>
                    <p className="sg-small" style={{ margin: "4px 0 0" }}>
                      {post.author_name || "تحلیلگر"} · {formatDate(post.created_at)}
                      {post.kind === "blog" ? ` · ${post.category}` : ""}
                    </p>
                  </div>
                  <span className={`sg-badge ${post.kind === "blog" ? "sg-badge--success" : "sg-badge--info"}`}>
                    <span className="sg-dot" />{post.kind === "blog" ? (post.published ? "مقاله منتشرشده" : "پیش‌نویس مقاله") : "توییت"}
                  </span>
                </div>
                <p style={{ margin: 0, whiteSpace: "pre-line" }}>{post.kind === "blog" && post.body.length > 400 ? `${post.body.slice(0, 400)}…` : post.body}</p>
                {post.deliveries && post.deliveries.length > 0 && (
                  <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
                    {post.deliveries.map((delivery) => (
                      <span key={delivery.id} className={`sg-badge ${delivery.status === "sent" ? "sg-badge--success" : "sg-badge--danger"}`} title={delivery.error || undefined}>
                        <span className="sg-dot" />
                        {PROVIDER_LABEL[delivery.provider] || delivery.provider}: {delivery.status === "sent" ? "ارسال شد" : "ناموفق"}
                      </span>
                    ))}
                  </div>
                )}
                <div className="sg-task__actions">
                  {post.kind === "blog" && post.slug && post.published && (
                    <Link href={`/blog/${post.slug}`} className="sg-btn sg-btn--glass sg-btn--sm">مشاهده در وبلاگ</Link>
                  )}
                  {manage && own && (
                    <button type="button" className="sg-btn sg-btn--danger sg-btn--sm" onClick={() => void remove(post.id)}>حذف</button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      </section>
    </>
  );
}

// ---------- Sources ----------

function SourceConnectBox({ source, xOAuth, onDone }: { source: AnalysisSource; xOAuth: boolean; onDone: () => Promise<void> | void }) {
  const connectable = ["telegram", "x", "instagram", "youtube", "linkedin"].includes(source.provider);
  const [botToken, setBotToken] = useState("");
  const [chatId, setChatId] = useState("");
  const [accessToken, setAccessToken] = useState("");
  const [autoPublish, setAutoPublish] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!connectable) return null;

  const oauthX = source.provider === "x" && xOAuth;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (source.provider === "telegram") {
        await api.connectSource(source.id, { bot_token: botToken.trim(), chat_id: chatId.trim(), auto_publish: autoPublish });
      } else if (oauthX) {
        const result = await api.startXConnect(source.id);
        window.location.href = result.authorize_url;
        return;
      } else {
        await api.connectSource(source.id, { access_token: accessToken.trim(), auto_publish: autoPublish });
      }
      setBotToken("");
      setChatId("");
      setAccessToken("");
      await onDone();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="sg-form-row" onSubmit={submit} style={{ marginTop: "var(--space-3)" }}>
      {source.provider === "telegram" && (
        <>
          <input className="sg-input" style={{ flex: "2 1 220px" }} dir="ltr" placeholder="توکن ربات تلگرام (123456:ABC…)" value={botToken} onChange={(e) => setBotToken(e.target.value)} required aria-label="توکن ربات تلگرام" />
          <input className="sg-input" style={{ flex: "1 1 160px" }} dir="ltr" placeholder="@channel یا chat_id" value={chatId} onChange={(e) => setChatId(e.target.value)} required aria-label="شناسه کانال تلگرام" />
          <span className="sg-small sg-muted" style={{ flex: "1 1 100%" }}>
            ربات را در کانال ادمین کنید تا عضویت و ارسال بررسی شود؛ توکن فقط در سرور ذخیره می‌شود و نمایش داده نمی‌شود.
          </span>
        </>
      )}
      {source.provider === "x" && !oauthX && (
        <>
          <input className="sg-input" style={{ flex: "2 1 260px" }} dir="ltr" placeholder="X access token" value={accessToken} onChange={(e) => setAccessToken(e.target.value)} required aria-label="توکن دسترسی ایکس" />
          <span className="sg-small sg-muted" style={{ flex: "1 1 100%" }}>
            اتصال OAuth ایکس روی سرور تنظیم نشده؛ می‌توانید access token حساب ایکس را وارد کنید.
          </span>
        </>
      )}
      {source.provider === "x" && oauthX && (
        <span className="sg-small sg-muted" style={{ flex: "1 1 100%" }}>
          با حساب ایکس وارد شوید تا مجوز خواندن و ارسال توییت داده شود (OAuth 2.0 PKCE).
        </span>
      )}
      {source.provider !== "telegram" && source.provider !== "x" && (
        <>
          <input className="sg-input" style={{ flex: "2 1 260px" }} dir="ltr" placeholder={`access token ${PROVIDER_LABEL[source.provider] || source.provider}`} value={accessToken} onChange={(e) => setAccessToken(e.target.value)} required aria-label="توکن دسترسی" />
          <span className="sg-small sg-muted" style={{ flex: "1 1 100%" }}>
            حساب با توکن رسمی همان شبکه بررسی و به‌عنوان منبع تحلیل «متصل» نمایش داده می‌شود.
          </span>
        </>
      )}
      {source.provider !== "x" && (
        <label className="sg-small" style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
          <input type="checkbox" checked={autoPublish} onChange={(e) => setAutoPublish(e.target.checked)} />
          ارسال خودکار توییت‌ها به این کانال
        </label>
      )}
      <button type="submit" className="sg-btn sg-btn--primary sg-btn--sm" disabled={busy}>
        {busy ? "در حال بررسی…" : oauthX ? "اتصال با X" : "اتصال و تأیید حساب"}
      </button>
      {error && <p className="sg-small" style={{ color: "var(--danger)", flex: "1 1 100%", margin: 0 }} role="alert">{error}</p>}
    </form>
  );
}

export function SourcesPanel({ user, xOAuth }: { user: AuthUser; xOAuth: boolean }) {
  const manage = isManager(user);
  const [sources, setSources] = useState<AnalysisSource[]>([]);
  const [provider, setProvider] = useState("telegram");
  const [title, setTitle] = useState("");
  const [handle, setHandle] = useState("");
  const [url, setUrl] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      setSources(await api.sources());
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      if (params.get("connected")) setNotice("حساب با موفقیت متصل شد و آماده نمایش/ارسال است.");
      else if (params.get("connect") === "failed") setNotice("اتصال حساب ناموفق بود؛ دوباره تلاش کنید.");
      if (params.has("connected") || params.has("connect")) window.history.replaceState({}, "", window.location.pathname);
    }
  }, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setBusy(true);
    setError("");
    try {
      await api.createSource({ provider, title: title.trim(), handle: handle.trim(), url: url.trim(), description: description.trim() });
      setTitle("");
      setHandle("");
      setUrl("");
      setDescription("");
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteSource(id);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function disconnect(id: string) {
    try {
      await api.disconnectSource(id);
      setNotice("اتصال حساب قطع شد.");
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function toggleAuto(source: AnalysisSource) {
    try {
      await api.updateSource(source.id, { auto_publish: !source.auto_publish });
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <>
      {notice && <p className="sg-small" style={{ margin: 0, color: "var(--brand-1)" }} role="status">{notice}</p>}
      {manage && (
        <section className="sg-glass sg-card sg-rise">
          <div className="sg-card__head">
            <div>
              <h3 className="sg-card__title">افزودن کانال یا شبکه اجتماعی</h3>
              <p className="sg-card__sub">کانال تحلیل، حساب شبکه اجتماعی یا وب‌سایت خود را به عنوان منبع تحلیل معرفی و حساب‌های واقعی را متصل کنید</p>
            </div>
            <span className="sg-badge sg-badge--info"><span className="sg-dot" />نقش: {ROLE_LABELS[user.role]}</span>
          </div>
          <form className="sg-form-row" onSubmit={submit}>
            <select className="sg-input" value={provider} onChange={(e) => setProvider(e.target.value)} aria-label="شبکه">
              {Object.entries(PROVIDER_LABEL).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            <input className="sg-input" style={{ flex: "2 1 200px" }} placeholder="عنوان منبع (مثلاً کانال تحلیل بازار)" value={title} onChange={(e) => setTitle(e.target.value)} required aria-label="عنوان منبع" />
            <input className="sg-input" style={{ flex: "1 1 160px" }} dir="ltr" placeholder="@handle" value={handle} onChange={(e) => setHandle(e.target.value)} aria-label="شناسه" />
            <input className="sg-input" style={{ flex: "2 1 240px" }} dir="ltr" placeholder="https://…" value={url} onChange={(e) => setUrl(e.target.value)} aria-label="لینک منبع" />
            <input className="sg-input" style={{ flex: "2 1 200px" }} placeholder="توضیح کوتاه" value={description} onChange={(e) => setDescription(e.target.value)} aria-label="توضیح منبع" />
            <button type="submit" className="sg-btn sg-btn--primary" disabled={busy || !title.trim()}>
              {busy ? "در حال ذخیره…" : "افزودن منبع"}
            </button>
          </form>
          {error && <p className="sg-small" style={{ color: "var(--danger)", marginTop: "var(--space-2)" }} role="alert">{error}</p>}
        </section>
      )}

      <section className="sg-glass sg-card sg-rise">
        <div className="sg-card__head">
          <div>
            <h3 className="sg-card__title">منابع تحلیل متصل‌شده</h3>
            <p className="sg-card__sub">کانال‌ها و شبکه‌های اجتماعی تحلیلگران؛ اتصال واقعی برای تلگرام، ایکس، اینستاگرام، یوتیوب و لینکدین</p>
          </div>
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(sources.length)} منبع</span>
        </div>
        {!manage && error && <p className="sg-small" style={{ color: "var(--danger)" }} role="alert">{error}</p>}
        {loading && <p className="sg-muted">در حال بارگذاری…</p>}
        {!loading && sources.length === 0 && <p className="sg-muted">هنوز منبعی اضافه نشده است.</p>}
        <div className="sg-grid-2" style={{ marginTop: "var(--space-4)" }}>
          {sources.map((source) => {
            const own = source.owner_id === user.id || user.role === "admin";
            const canAuto = source.provider === "telegram" || source.provider === "x";
            return (
              <article key={source.id} className="sg-glass sg-card">
                <div className="sg-card__head">
                  <div>
                    <h4 className="sg-card__title">{source.title}</h4>
                    <p className="sg-card__sub">
                      {PROVIDER_LABEL[source.provider] || source.provider}
                      {source.handle ? ` · ${source.handle}` : ""} · {source.author_name || "تحلیلگر"}
                    </p>
                  </div>
                  <span className={`sg-badge ${source.connected ? "sg-badge--success" : "sg-badge--info"}`}>
                    <span className="sg-dot" />{source.connected ? "متصل" : "منبع تحلیل"}
                  </span>
                </div>
                {source.description && <p className="sg-small" style={{ margin: 0 }}>{source.description}</p>}
                {source.connected && (
                  <p className="sg-small sg-muted" style={{ margin: 0 }}>
                    {source.connected_at ? `اتصال از ${formatDate(source.connected_at)}` : "حساب متصل است"}
                    {source.auto_publish && canAuto ? " · ارسال خودکار فعال" : ""}
                  </p>
                )}
                {manage && own && source.connected && canAuto && (
                  <label className="sg-small" style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", marginTop: "var(--space-2)" }}>
                    <input type="checkbox" checked={source.auto_publish} onChange={() => void toggleAuto(source)} />
                    ارسال خودکار توییت‌ها به این حساب
                  </label>
                )}
                {manage && own && !source.connected && (
                  <SourceConnectBox source={source} xOAuth={xOAuth} onDone={load} />
                )}
                <div className="sg-task__actions">
                  {source.url && (
                    <a href={source.url} target="_blank" rel="noopener noreferrer" className="sg-btn sg-btn--glass sg-btn--sm" dir="ltr">
                      باز کردن منبع
                    </a>
                  )}
                  {manage && own && source.connected && (
                    <button type="button" className="sg-btn sg-btn--glass sg-btn--sm" onClick={() => void disconnect(source.id)}>قطع اتصال</button>
                  )}
                  {manage && own && (
                    <button type="button" className="sg-btn sg-btn--danger sg-btn--sm" onClick={() => void remove(source.id)}>حذف</button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      </section>
    </>
  );
}

// ---------- Datasets (inside analysis tab) ----------

export function DatasetsCard({ user, onChange }: { user: AuthUser; onChange: (items: DatasetItem[]) => void }) {
  const manage = isManager(user);
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<"manual" | "file" | "link">("manual");
  const [content, setContent] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [fileName, setFileName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fileRef = useRef<HTMLInputElement | null>(null);

  const load = useCallback(async () => {
    try {
      const items = await api.datasets();
      setDatasets(items);
      onChange(items);
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  }, [onChange]);

  useEffect(() => {
    void load();
  }, [load]);

  async function pickFile(file: File | null) {
    if (!file) return;
    setFileName(file.name);
    if (file.size > 4_000_000) {
      setError("حجم فایل حداکثر ۴ مگابایت است");
      return;
    }
    setContent(await file.text());
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError("");
    try {
      await api.createDataset({
        name: name.trim(),
        kind,
        content: kind === "link" ? undefined : content,
        source_url: kind === "link" ? sourceUrl.trim() : undefined,
      });
      setName("");
      setContent("");
      setSourceUrl("");
      setFileName("");
      if (fileRef.current) fileRef.current.value = "";
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteDataset(id);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <section className="sg-glass sg-card sg-rise">
      <div className="sg-card__head">
        <div>
          <h3 className="sg-card__title">داده‌های ورودی تحلیل</h3>
          <p className="sg-card__sub">ورود دستی (CSV/JSON)، بارگذاری فایل یا ثبت لینک منبع داده</p>
        </div>
        <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(datasets.length)} مجموعه داده</span>
      </div>

      {manage && (
        <form className="sg-form-row" onSubmit={submit}>
          <input className="sg-input" style={{ flex: "2 1 200px" }} placeholder="نام مجموعه داده" value={name} onChange={(e) => setName(e.target.value)} required aria-label="نام مجموعه داده" />
          <select className="sg-input" value={kind} onChange={(e) => { setKind(e.target.value as "manual" | "file" | "link"); setContent(""); setFileName(""); }} aria-label="نحوه ورود داده">
            <option value="manual">ورود دستی متن/CSV/JSON</option>
            <option value="file">بارگذاری فایل</option>
            <option value="link">لینک منبع داده</option>
          </select>
          {kind === "manual" && (
            <textarea className="sg-input" style={{ flex: "1 1 100%", minHeight: 80 }} dir="ltr" placeholder="متن CSV با سرستون‌ها یا آرایه JSON" value={content} onChange={(e) => setContent(e.target.value)} aria-label="محتوای داده" />
          )}
          {kind === "file" && (
            <label className="sg-small" style={{ flex: "1 1 240px", display: "grid", gap: "var(--space-1)" }}>
              <span>فایل CSV یا JSON (حداکثر ۴ مگابایت و ۵۰۰۰ ردیف)</span>
              <input ref={fileRef} type="file" accept=".csv,.json,.txt,text/csv,application/json" onChange={(e) => void pickFile(e.target.files?.[0] || null)} />
              {fileName && <span className="sg-mono">{fileName}</span>}
            </label>
          )}
          {kind === "link" && (
            <input className="sg-input" style={{ flex: "1 1 260px" }} dir="ltr" placeholder="https://…" value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} aria-label="لینک منبع داده" />
          )}
          <button type="submit" className="sg-btn sg-btn--primary" disabled={busy || !name.trim() || (kind !== "link" && !content.trim())}>
            {busy ? "در حال ذخیره…" : "ثبت داده"}
          </button>
        </form>
      )}
      {error && <p className="sg-small" style={{ color: "var(--danger)", marginTop: "var(--space-2)" }} role="alert">{error}</p>}

      <div style={{ display: "grid", gap: "var(--space-2)", marginTop: "var(--space-4)" }}>
        {datasets.length === 0 && <p className="sg-muted">هنوز داده‌ای ثبت نشده است.</p>}
        {datasets.map((ds) => (
          <article key={ds.id} className="sg-task" style={{ padding: "var(--space-3) var(--space-4)" }}>
            <div className="sg-task__head">
              <div>
                <h4 className="sg-task__title">{ds.name}</h4>
                <p className="sg-small" style={{ margin: "4px 0 0" }}>
                  {ds.kind === "manual" ? "ورود دستی" : ds.kind === "file" ? "فایل" : "لینک"} · {ds.format}
                  {ds.rows_count > 0 ? ` · ${faNum.format(ds.rows_count)} ردیف` : ""}
                  {ds.source_url ? ` · ${ds.source_url}` : ""}
                </p>
              </div>
              <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center" }}>
                <span className="sg-badge sg-badge--info"><span className="sg-dot" />{ds.id}</span>
                {manage && (ds.owner_id === user.id || user.role === "admin") && (
                  <button type="button" className="sg-btn sg-btn--danger sg-btn--sm" onClick={() => void remove(ds.id)}>حذف</button>
                )}
              </div>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

// ---------- Admin: users + role permissions ----------

export function AdminPanel({ user }: { user: AuthUser }) {
  const [users, setUsers] = useState<AuthUserRow[]>([]);
  const [permissions, setPermissions] = useState<PermissionMatrix | null>(null);
  const [draft, setDraft] = useState<Record<string, Record<string, boolean>>>({});
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const [u, p] = await Promise.all([api.adminUsers(), api.permissions()]);
      setUsers(u);
      setPermissions(p);
      setDraft(p.matrix);
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function changeRole(id: number, role: string) {
    setBusy(`user-${id}`);
    setError("");
    setNotice("");
    try {
      await api.setUserRole(id, role);
      await load();
      setNotice("نقش کاربر به‌روزرسانی شد.");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy("");
    }
  }

  async function savePermissions(role: string) {
    setBusy(`perm-${role}`);
    setError("");
    setNotice("");
    try {
      const sections = (permissions?.sections || []).filter((section) => draft[role]?.[section]);
      const updated = await api.setRolePermissions(role, sections);
      setPermissions(updated);
      setDraft(updated.matrix);
      setNotice(`دسترسی‌های نقش ${ROLE_LABELS[role] || role} ذخیره شد.`);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy("");
    }
  }

  const editableRoles = useMemo(() => (permissions?.roles || []).filter((role) => role !== "admin"), [permissions]);

  if (user.role !== "admin") {
    return (
      <section className="sg-glass sg-card">
        <h3 className="sg-card__title">دسترسی محدود</h3>
        <p className="sg-muted">این بخش فقط برای ادمین اصلی فعال است.</p>
      </section>
    );
  }

  return (
    <>
      {error && <p className="sg-small" style={{ color: "var(--danger)" }} role="alert">{error}</p>}
      {notice && <p className="sg-small" style={{ color: "var(--brand-1)" }} role="status">{notice}</p>}

      <section className="sg-glass sg-card sg-rise">
        <div className="sg-card__head">
          <div>
            <h3 className="sg-card__title">کاربران و نقش‌ها</h3>
            <p className="sg-card__sub">مصرف‌کننده = استفاده از سیگنال و پلن‌ها؛ تحلیلگر = ساخت تسک، داده، پلن، وبلاگ، توییت و منابع؛ ادمین = دسترسی کامل</p>
          </div>
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(users.length)} کاربر</span>
        </div>
        <div style={{ overflowX: "auto" }}>
          <table className="sg-table" style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr>
                <th style={{ textAlign: "right", padding: "var(--space-2)" }}>کاربر</th>
                <th style={{ textAlign: "right", padding: "var(--space-2)" }}>ورود</th>
                <th style={{ textAlign: "right", padding: "var(--space-2)" }}>نقش</th>
              </tr>
            </thead>
            <tbody>
              {users.map((row) => (
                <tr key={row.id}>
                  <td style={{ padding: "var(--space-2)" }}>
                    {row.name || "—"}
                    <div className="sg-small sg-mono" dir="ltr">{row.phone || row.email || `#${row.id}`}</div>
                  </td>
                  <td style={{ padding: "var(--space-2)" }}>{row.provider}</td>
                  <td style={{ padding: "var(--space-2)" }}>
                    <select
                      className="sg-input"
                      value={row.role}
                      disabled={busy === `user-${row.id}`}
                      onChange={(e) => void changeRole(row.id, e.target.value)}
                      aria-label={`نقش ${row.name || row.phone || row.email || row.id}`}
                    >
                      {["consumer", "analyst", "admin"].map((role) => (
                        <option key={role} value={role}>{ROLE_LABELS[role]}</option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="sg-glass sg-card sg-rise">
        <div className="sg-card__head">
          <div>
            <h3 className="sg-card__title">کنترل دسترسی بخش‌ها</h3>
            <p className="sg-card__sub">برای هر نقش مشخص کنید کدام بخش‌های برنامه در منو و API در دسترس باشند. نقش ادمین همیشه دسترسی کامل دارد.</p>
          </div>
        </div>
        {permissions && (
          <div style={{ overflowX: "auto" }}>
            <table className="sg-table" style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  <th style={{ textAlign: "right", padding: "var(--space-2)" }}>بخش</th>
                  {permissions.roles.map((role) => (
                    <th key={role} style={{ textAlign: "center", padding: "var(--space-2)" }}>{ROLE_LABELS[role] || role}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {permissions.sections.map((section) => (
                  <tr key={section}>
                    <td style={{ padding: "var(--space-2)" }}>
                      {SECTION_LABEL[section] || section}
                      <span className="sg-small sg-mono" style={{ marginInlineStart: "var(--space-2)", color: "var(--text-muted)" }}>{section}</span>
                    </td>
                    {permissions.roles.map((role) => (
                      <td key={role} style={{ textAlign: "center", padding: "var(--space-2)" }}>
                        {role === "admin" ? (
                          <input type="checkbox" checked disabled aria-label={`${section} برای ادمین`} />
                        ) : (
                          <input
                            type="checkbox"
                            checked={Boolean(draft[role]?.[section])}
                            onChange={(e) =>
                              setDraft((prev) => ({
                                ...prev,
                                [role]: { ...(prev[role] || {}), [section]: e.target.checked },
                              }))
                            }
                            aria-label={`${SECTION_LABEL[section] || section} برای ${ROLE_LABELS[role] || role}`}
                          />
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ display: "flex", gap: "var(--space-3)", flexWrap: "wrap", marginTop: "var(--space-4)" }}>
              {editableRoles.map((role) => (
                <button
                  key={role}
                  type="button"
                  className="sg-btn sg-btn--primary"
                  disabled={busy === `perm-${role}`}
                  onClick={() => void savePermissions(role)}
                >
                  {busy === `perm-${role}` ? "در حال ذخیره…" : `ذخیره دسترسی ${ROLE_LABELS[role] || role}`}
                </button>
              ))}
            </div>
          </div>
        )}
      </section>
    </>
  );
}


// ---------- App settings (admin) ----------

export function SettingsPanel({ user, onSaved }: { user: AuthUser; onSaved?: () => void }) {
  const [data, setData] = useState<AppSettings | null>(null);
  const [draft, setDraft] = useState<Record<string, string | boolean>>({});
  const [secrets, setSecrets] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);

  const applyData = useCallback((next: AppSettings) => {
    setData(next);
    const values: Record<string, string | boolean> = {};
    for (const field of next.fields) {
      values[field.key] = field.type === "secret" ? "" : field.value;
    }
    setDraft(values);
    setSecrets({});
  }, []);

  const load = useCallback(async () => {
    try {
      applyData(await api.settings());
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, [applyData]);

  useEffect(() => {
    void load();
  }, [load]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!data) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const payload: Record<string, string | boolean> = {};
      for (const field of data.fields) {
        if (field.type === "secret") {
          const typed = (secrets[field.key] || "").trim();
          if (typed) payload[field.key] = typed;
        } else {
          payload[field.key] = draft[field.key] ?? "";
        }
      }
      const saved = await api.saveSettings(payload);
      applyData(saved);
      setNotice("تنظیمات ذخیره و در همین لحظه اعمال شد.");
      onSaved?.();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <section className="sg-glass sg-card"><p className="sg-muted">در حال بارگذاری تنظیمات…</p></section>;
  if (!data) return <section className="sg-glass sg-card"><p className="sg-small" style={{ color: "var(--danger)" }} role="alert">{error || "تنظیمات در دسترس نیست."}</p></section>;

  const groups: Array<{ id: string; label: string; fields: AppSettings["fields"] }> = [];
  for (const field of data.fields) {
    let group = groups.find((g) => g.id === field.group);
    if (!group) {
      group = { id: field.group, label: field.group_label, fields: [] };
      groups.push(group);
    }
    group.fields.push(field);
  }
  const canEdit = data.can_edit && user.role === "admin";

  return (
    <>
      <section className="sg-glass sg-card sg-rise">
        <div className="sg-card__head">
          <div>
            <h3 className="sg-card__title">تنظیمات برنامه</h3>
            <p className="sg-card__sub">
              مقادیر پیکربندی سرویس‌ها؛ تغییرات بدون ری‌استارت اعمال می‌شوند و مقادیر محرمانه هرگز نمایش داده نمی‌شوند.
            </p>
          </div>
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{data.updated_at ? `آخرین تغییر: ${formatDate(data.updated_at)}` : "مقادیر پیش‌فرض env"}</span>
        </div>
        {!canEdit && (
          <p className="sg-small sg-muted" style={{ margin: 0 }}>
            شما فقط امکان مشاهده تنظیمات را دارید؛ تغییر آن‌ها فقط با نقش ادمین ممکن است.
          </p>
        )}
        {error && <p className="sg-small" style={{ color: "var(--danger)" }} role="alert">{error}</p>}
        {notice && <p className="sg-small" style={{ color: "var(--brand-1)" }} role="status">{notice}</p>}
      </section>

      <form onSubmit={save} style={{ display: "grid", gap: "var(--space-4)" }}>
        {groups.map((group) => (
          <section key={group.id} className="sg-glass sg-card sg-rise">
            <div className="sg-card__head">
              <div>
                <h3 className="sg-card__title">{group.label}</h3>
              </div>
            </div>
            <div style={{ display: "grid", gap: "var(--space-3)" }}>
              {group.fields.map((field) => {
                const id = `setting-${field.key}`;
                const sourceBadge = field.source === "override"
                  ? <span className="sg-badge sg-badge--success"><span className="sg-dot" />ذخیره در برنامه</span>
                  : <span className="sg-badge sg-badge--info"><span className="sg-dot" />از env</span>;
                if (field.type === "bool") {
                  return (
                    <div key={field.key} style={{ display: "grid", gap: "var(--space-1)" }}>
                      <label htmlFor={id} className="sg-small" style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", fontWeight: 600 }}>
                        <input
                          id={id}
                          type="checkbox"
                          disabled={!canEdit}
                          checked={Boolean(draft[field.key])}
                          onChange={(e) => setDraft({ ...draft, [field.key]: e.target.checked })}
                        />
                        {field.label}
                      </label>
                      {field.hint && <span className="sg-small sg-muted">{field.hint}</span>}
                    </div>
                  );
                }
                const secret = field.type === "secret";
                return (
                  <div key={field.key} style={{ display: "grid", gap: "var(--space-1)" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", flexWrap: "wrap" }}>
                      <label htmlFor={id} className="sg-small" style={{ fontWeight: 600 }}>{field.label}</label>
                      {secret && (
                        <span className={`sg-badge ${field.configured ? "sg-badge--success" : "sg-badge--warning"}`}>
                          <span className="sg-dot" />{field.configured ? "تنظیم‌شده" : "تنظیم‌نشده"}
                        </span>
                      )}
                      {sourceBadge}
                    </div>
                    {secret ? (
                      <input
                        id={id}
                        className="sg-input"
                        dir="ltr"
                        type="password"
                        autoComplete="new-password"
                        disabled={!canEdit}
                        placeholder={field.configured ? "ذخیره شده — برای تغییر مقدار جدید وارد کنید" : "مقدار را وارد کنید"}
                        value={secrets[field.key] || ""}
                        onChange={(e) => setSecrets({ ...secrets, [field.key]: e.target.value })}
                      />
                    ) : (
                      <input
                        id={id}
                        className="sg-input"
                        dir="ltr"
                        type={field.type === "url" ? "url" : "text"}
                        disabled={!canEdit}
                        value={String(draft[field.key] ?? "")}
                        onChange={(e) => setDraft({ ...draft, [field.key]: e.target.value })}
                      />
                    )}
                    {field.hint && <span className="sg-small sg-muted">{field.hint}</span>}
                  </div>
                );
              })}
            </div>
          </section>
        ))}
        {canEdit && (
          <div style={{ display: "flex", gap: "var(--space-3)", alignItems: "center", flexWrap: "wrap" }}>
            <button type="submit" className="sg-btn sg-btn--primary" disabled={busy}>
              {busy ? "در حال ذخیره…" : "ذخیره تنظیمات"}
            </button>
            <button type="button" className="sg-btn sg-btn--glass" onClick={() => void load()} disabled={busy}>
              بازگردانی مقادیر ذخیره‌شده
            </button>
          </div>
        )}
      </form>
    </>
  );
}

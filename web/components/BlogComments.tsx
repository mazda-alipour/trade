"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { getToken } from "@/lib/api";
import { getUser, type AuthUser } from "@/lib/auth";
import { UserAvatar } from "@/components/UserAvatar";

type Comment = {
  id: string;
  slug: string;
  user_id: number;
  author_name: string;
  author_avatar: string | null;
  author_role: string;
  body: string;
  created_at: string;
};

const faDate = new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium", timeStyle: "short" });
const roleLabel: Record<string, string> = { analyst: "تحلیلگر", admin: "ادمین", consumer: "مصرف‌کننده" };

export function BlogComments({ slug }: { slug: string }) {
  const [comments, setComments] = useState<Comment[]>([]);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await fetch(`/api/content/blog/${encodeURIComponent(slug)}/comments`, { cache: "no-store" });
      if (res.ok) setComments((await res.json()) as Comment[]);
    } catch {
      /* keep empty list */
    } finally {
      setLoading(false);
    }
  }, [slug]);

  useEffect(() => {
    setUser(getUser());
    void load();
  }, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const text = body.trim();
    if (text.length < 2) {
      setError("متن نظر خیلی کوتاه است.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`/api/content/blog/${encodeURIComponent(slug)}/comments`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` },
        body: JSON.stringify({ body: text }),
      });
      const data = (await res.json().catch(() => null)) as (Comment & { detail?: string }) | null;
      if (!res.ok) throw new Error(data?.detail || `خطای سرور (${res.status})`);
      setComments((prev) => [...prev, data as Comment]);
      setBody("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "ثبت نظر ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setError("");
    try {
      const res = await fetch(`/api/content/blog/comments/${encodeURIComponent(id)}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!res.ok) {
        const data = (await res.json().catch(() => null)) as { detail?: string } | null;
        throw new Error(data?.detail || "حذف نظر ناموفق بود");
      }
      setComments((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "حذف نظر ناموفق بود");
    }
  }

  return (
    <section className="sg-glass sg-card sg-comments" aria-labelledby="comments-title">
      <div className="sg-card__head">
        <div>
          <h2 id="comments-title" className="sg-card__title">دیدگاه‌ها</h2>
          <p className="sg-card__sub">پرسش‌ها و نکته‌های خود را درباره این مقاله بنویسید.</p>
        </div>
        <span className="sg-badge sg-badge--info"><span className="sg-dot" />{new Intl.NumberFormat("fa-IR").format(comments.length)} نظر</span>
      </div>

      {user ? (
        <form className="sg-comment-form" onSubmit={submit}>
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
            <UserAvatar user={user} size={30} />
            <span className="sg-small">شما به‌عنوان <strong>{user.name || user.email || user.phone}</strong> نظر می‌دهید.</span>
          </div>
          <textarea
            className="sg-input"
            placeholder="متن دیدگاه…"
            value={body}
            onChange={(e) => setBody(e.target.value)}
            maxLength={2000}
            required
            aria-label="متن دیدگاه"
          />
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-3)", flexWrap: "wrap" }}>
            <button type="submit" className="sg-btn sg-btn--primary sg-btn--sm" disabled={busy}>
              {busy ? "در حال ثبت…" : "ثبت دیدگاه"}
            </button>
            <span className="sg-small sg-muted">{new Intl.NumberFormat("fa-IR").format(body.length)} / ۲۰۰۰</span>
          </div>
        </form>
      ) : (
        <p className="sg-small" style={{ margin: 0 }}>
          برای ثبت دیدگاه ابتدا <Link href={`/login?next=/blog/${encodeURIComponent(slug)}`}>وارد حساب</Link> شوید.
        </p>
      )}

      {error && <p className="sg-small" style={{ color: "var(--danger)", margin: 0 }} role="alert">{error}</p>}
      {loading && <p className="sg-muted sg-small" style={{ margin: 0 }}>در حال بارگذاری دیدگاه‌ها…</p>}
      {!loading && comments.length === 0 && (
        <p className="sg-small sg-muted" style={{ margin: 0 }}>هنوز دیدگاهی ثبت نشده؛ اولین نفر باشید.</p>
      )}
      {comments.map((comment) => (
        <article key={comment.id} className="sg-comment">
          <div className="sg-comment__head">
            <UserAvatar user={{ name: comment.author_name, avatar: comment.author_avatar }} size={30} />
            <strong style={{ fontSize: "var(--text-sm)" }}>{comment.author_name}</strong>
            <span className="sg-badge sg-badge--info">{roleLabel[comment.author_role] || comment.author_role}</span>
            <span className="sg-small sg-muted" style={{ marginInlineStart: "auto" }}>
              {faDate.format(new Date(comment.created_at))}
            </span>
          </div>
          <p className="sg-comment__body">{comment.body}</p>
          {user && (user.role === "admin" || user.id === comment.user_id) && (
            <div>
              <button type="button" className="sg-btn sg-btn--danger sg-btn--sm" onClick={() => void remove(comment.id)}>
                حذف دیدگاه
              </button>
            </div>
          )}
        </article>
      ))}
    </section>
  );
}

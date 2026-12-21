import type { Metadata } from "next";
import Link from "next/link";
import { PublicShell } from "@/components/PublicShell";
import { getAllPosts } from "@/lib/content";
import { SITE_URL } from "@/lib/seo";

export const metadata: Metadata = {
  title: "وبلاگ",
  description:
    "مقاله‌های TradeForce درباره سیگنال مبتنی بر شواهد، اعتبارسنجی آماری CPCV/DSR/PBO، مدیریت ریسک و معماری داده کرالر.",
  alternates: { canonical: "/blog" },
  openGraph: {
    type: "website",
    locale: "fa_IR",
    url: `${SITE_URL}/blog`,
    siteName: "TradeForce",
    title: "وبلاگ TradeForce",
    description:
      "مقاله‌های تخصصی درباره سیگنال مبتنی بر شواهد، اعتبارسنجی آماری، مدیریت ریسک و زیرساخت داده بازار.",
  },
};

export const dynamic = "force-dynamic";

const faNum = new Intl.NumberFormat("fa-IR");

type Search = { category?: string; q?: string };

function blogHref(params: Search): string {
  const qs = new URLSearchParams();
  if (params.category) qs.set("category", params.category);
  if (params.q) qs.set("q", params.q);
  const query = qs.toString();
  return query ? `/blog?${query}` : "/blog";
}

export default async function BlogPage({ searchParams }: { searchParams: Promise<Search> }) {
  const { category = "", q = "" } = await searchParams;
  const posts = await getAllPosts();
  const categories = Array.from(new Set(posts.map((post) => post.category)));
  const term = q.trim().toLowerCase();
  const filtered = posts.filter((post) => {
    if (category && post.category !== category) return false;
    if (!term) return true;
    return [post.title, post.description, post.lead, post.category].some((value) => value.toLowerCase().includes(term));
  });
  const featured = filtered[0];
  const rest = filtered.slice(1);
  const totalComments = posts.reduce((sum, post) => sum + (post.comments || 0), 0);

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Blog",
    name: "وبلاگ TradeForce",
    url: `${SITE_URL}/blog`,
    inLanguage: "fa-IR",
    blogPost: posts.map((post) => ({
      "@type": "BlogPosting",
      headline: post.title,
      datePublished: post.date,
      url: `${SITE_URL}/blog/${post.slug}`,
    })),
  };

  return (
    <PublicShell>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />

      <header className="sg-glass sg-card sg-blog-hero">
        <p className="sg-hero__eyebrow" style={{ margin: 0 }}>وبلاگ TradeForce</p>
        <h1>روش‌شناسی، اعتبارسنجی و زیرساخت تحلیل بازار</h1>
        <p>
          مقاله‌های کاربردی درباره سیگنال مبتنی بر شواهد، کنترل ریسک، اعتبارسنجی آماری و داده بازار؛
          همراه با دیدگاه خوانندگان و تحلیلگران.
        </p>
        <div className="sg-blog-stats">
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(posts.length)} مقاله</span>
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(categories.length)} دسته‌بندی</span>
          <span className="sg-badge sg-badge--info"><span className="sg-dot" />{faNum.format(totalComments)} دیدگاه</span>
        </div>
      </header>

      <div className="sg-blog-layout">
        <div style={{ display: "grid", gap: "var(--space-5)", minWidth: 0 }}>
          <div className="sg-blog-filter" role="navigation" aria-label="فیلتر دسته‌بندی">
            <Link href={blogHref({ q })} aria-current={!category ? "true" : undefined}>همه</Link>
            {categories.map((item) => (
              <Link key={item} href={blogHref({ category: item, q })} aria-current={category === item ? "true" : undefined}>
                {item}
              </Link>
            ))}
            <form action="/blog" method="get" style={{ display: "flex", gap: "var(--space-2)", marginInlineStart: "auto" }}>
              {category && <input type="hidden" name="category" value={category} />}
              <input className="sg-input" name="q" defaultValue={q} placeholder="جستجو در مقاله‌ها…" aria-label="جستجو در مقاله‌ها" style={{ height: 36, width: 190 }} />
              <button type="submit" className="sg-btn sg-btn--glass sg-btn--sm">جستجو</button>
            </form>
          </div>

          {filtered.length === 0 && (
            <section className="sg-glass sg-card">
              <p className="sg-muted" style={{ margin: 0 }}>مقاله‌ای با این فیلتر پیدا نشد.</p>
              <Link href="/blog" className="sg-btn sg-btn--glass sg-btn--sm" style={{ marginTop: "var(--space-3)" }}>نمایش همه مقاله‌ها</Link>
            </section>
          )}

          {featured && (
            <article className="sg-glass sg-card sg-post-featured">
              <Link href={`/blog/${featured.slug}`} className="sg-post-featured__cover" aria-label={featured.title}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={featured.cover} alt={featured.title} />
              </Link>
              <div className="sg-post-featured__body">
                <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center", flexWrap: "wrap" }}>
                  <span className="sg-badge sg-badge--info">{featured.category}</span>
                  <span className="sg-badge sg-badge--success"><span className="sg-dot" />مقاله ویژه</span>
                </div>
                <h2>
                  <Link href={`/blog/${featured.slug}`} style={{ textDecoration: "none" }}>{featured.title}</Link>
                </h2>
                <p className="sg-card__sub" style={{ margin: 0 }}>{featured.description}</p>
                <div className="sg-post-card__meta">
                  <span>{featured.dateLabel}</span>
                  <span>{faNum.format(featured.readingMinutes)} دقیقه مطالعه</span>
                  <span>{faNum.format(featured.comments || 0)} دیدگاه</span>
                </div>
                <Link href={`/blog/${featured.slug}`} className="sg-feature-card__more">خواندن مقاله ←</Link>
              </div>
            </article>
          )}

          {rest.length > 0 && (
            <div className="sg-post-grid" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))" }}>
              {rest.map((post) => (
                <article key={post.slug} className="sg-glass sg-card sg-post-card">
                  <Link href={`/blog/${post.slug}`} className="sg-post-card__media" aria-label={post.title}>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={post.cover} alt={post.title} loading="lazy" />
                  </Link>
                  <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center", flexWrap: "wrap" }}>
                    <span className="sg-badge sg-badge--info">{post.category}</span>
                    <span className="sg-small">{post.dateLabel}</span>
                  </div>
                  <h2 className="sg-card__title">
                    <Link href={`/blog/${post.slug}`}>{post.title}</Link>
                  </h2>
                  <p className="sg-card__sub" style={{ margin: 0 }}>{post.description}</p>
                  <div className="sg-post-card__meta">
                    <span>{faNum.format(post.readingMinutes)} دقیقه مطالعه</span>
                    <span>{faNum.format(post.comments || 0)} دیدگاه</span>
                  </div>
                  <Link href={`/blog/${post.slug}`} className="sg-feature-card__more">ادامه مطلب ←</Link>
                </article>
              ))}
            </div>
          )}
        </div>

        <aside className="sg-blog-aside" aria-label="ستون کناری وبلاگ">
          <section className="sg-glass sg-card">
            <h3 className="sg-card__title" style={{ fontSize: "var(--text-md)", marginBottom: "var(--space-3)" }}>دسته‌بندی‌ها</h3>
            <ul className="sg-blog-aside__list">
              {categories.map((item) => {
                const count = posts.filter((post) => post.category === item).length;
                return (
                  <li key={item}>
                    <Link href={blogHref({ category: item, q })} aria-current={category === item ? "true" : undefined}>
                      <span>{item}</span>
                      <span className="sg-small sg-muted">{faNum.format(count)}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>

          <section className="sg-glass sg-card">
            <h3 className="sg-card__title" style={{ fontSize: "var(--text-md)", marginBottom: "var(--space-3)" }}>تازه‌ترین مقاله‌ها</h3>
            <ul className="sg-blog-aside__list">
              {posts.slice(0, 4).map((post) => (
                <li key={post.slug}>
                  <Link href={`/blog/${post.slug}`}>
                    <span>{post.title}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>

          <section className="sg-glass sg-card">
            <h3 className="sg-card__title" style={{ fontSize: "var(--text-md)", marginBottom: "var(--space-2)" }}>داشبورد TradeForce</h3>
            <p className="sg-small sg-muted" style={{ margin: "0 0 var(--space-3)" }}>
              سیگنال‌های مبتنی بر شواهد، سقف ضرر ماهانه ۵٪ و امتیاز تحلیلگران را در داشبورد ببینید.
            </p>
            <Link href="/overview" className="sg-btn sg-btn--primary sg-btn--sm">ورود به داشبورد</Link>
          </section>
        </aside>
      </div>
    </PublicShell>
  );
}

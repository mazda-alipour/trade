import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArticleTools } from "@/components/ArticleTools";
import { BlogComments } from "@/components/BlogComments";
import { PublicShell } from "@/components/PublicShell";
import { getAllPosts, getAnyPost } from "@/lib/content";
import { SITE_URL } from "@/lib/seo";

type Params = { slug: string };

const faNum = new Intl.NumberFormat("fa-IR");

export async function generateMetadata({ params }: { params: Promise<Params> }): Promise<Metadata> {
  const { slug } = await params;
  const post = await getAnyPost(slug);
  if (!post) return { title: "مقاله یافت نشد" };
  const url = `${SITE_URL}/blog/${post.slug}`;
  return {
    title: post.title,
    description: post.description,
    alternates: { canonical: `/blog/${post.slug}` },
    openGraph: {
      type: "article",
      locale: "fa_IR",
      url,
      siteName: "TradeForce",
      title: post.title,
      description: post.description,
      publishedTime: post.date,
      authors: ["TradeForce"],
      tags: [post.category],
    },
    twitter: { card: "summary", title: post.title, description: post.description },
  };
}

export default async function BlogPostPage({ params }: { params: Promise<Params> }) {
  const { slug } = await params;
  const post = await getAnyPost(slug);
  if (!post) notFound();
  const url = `${SITE_URL}/blog/${post.slug}`;
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    headline: post.title,
    description: post.description,
    datePublished: post.date,
    dateModified: post.date,
    inLanguage: "fa-IR",
    mainEntityOfPage: url,
    author: { "@type": "Organization", name: "TradeForce", url: SITE_URL },
    publisher: { "@type": "Organization", name: "TradeForce", url: SITE_URL },
    articleSection: post.category,
    commentCount: post.comments || 0,
  };
  const allPosts = await getAllPosts();
  const related = allPosts.filter((p) => p.slug !== post.slug && p.category === post.category).slice(0, 2);
  const fallbackRelated = allPosts.filter((p) => p.slug !== post.slug).slice(0, 2);
  const relatedPosts = related.length > 0 ? related : fallbackRelated;
  const sectionIds = post.sections.map((_, idx) => `section-${idx + 1}`);

  return (
    <PublicShell>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />

      <div className="sg-article-layout">
        <article className="sg-public-article" style={{ maxWidth: "none", margin: 0 }}>
          <nav className="sg-small" aria-label="مسیر صفحه" style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
            <Link href="/">خانه</Link>
            <span aria-hidden="true">/</span>
            <Link href="/blog">وبلاگ</Link>
            <span aria-hidden="true">/</span>
            <Link href={`/blog?category=${encodeURIComponent(post.category)}`}>{post.category}</Link>
          </nav>

          <header className="sg-glass sg-card sg-public-article__head">
            <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center", flexWrap: "wrap" }}>
              <span className="sg-badge sg-badge--info">{post.category}</span>
              <span className="sg-badge sg-badge--success"><span className="sg-dot" />{faNum.format(post.readingMinutes)} دقیقه مطالعه</span>
            </div>
            <h1>{post.title}</h1>
            <p className="sg-public-article__lead">{post.lead}</p>
            <div className="sg-article-meta">
              <span className="sg-article-meta__author">
                <span className="sg-avatar sg-avatar--fallback" aria-hidden="true">T</span>
                تحریریه TradeForce
              </span>
              <span>{post.dateLabel}</span>
              <span>{faNum.format(post.comments || 0)} دیدگاه</span>
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="sg-article-cover" src={post.cover} alt={post.title} />
          </header>

          <div className="sg-glass sg-card sg-article-body">
            {post.sections.map((section, idx) => (
              <section key={`${section.heading}-${idx}`}>
                <h2 id={sectionIds[idx]}>{section.heading}</h2>
                {section.paragraphs.map((paragraph, pIdx) => (
                  <p key={pIdx}>{paragraph}</p>
                ))}
              </section>
            ))}
            <div className="sg-glass sg-card" style={{ padding: "var(--space-4)", marginTop: "var(--space-2)" }}>
              <p className="sg-small" style={{ margin: 0 }}>
                این مقاله بخشی از روش‌شناسی TradeForce است؛ هر سیگنال در داشبورد همراه شواهد، سطح اطمینان و شرط ابطال منتشر می‌شود.
              </p>
            </div>
          </div>

          <BlogComments slug={post.slug} />
        </article>

        <aside className="sg-blog-aside" aria-label="ابزارهای مقاله">
          <section className="sg-glass sg-card">
            <h3 className="sg-card__title" style={{ fontSize: "var(--text-md)", marginBottom: "var(--space-3)" }}>فهرست مطالب</h3>
            <nav className="sg-toc" aria-label="فهرست مطالب">
              {post.sections.map((section, idx) => (
                <a key={`${section.heading}-${idx}`} href={`#${sectionIds[idx]}`}>{section.heading}</a>
              ))}
            </nav>
          </section>

          <section className="sg-glass sg-card">
            <h3 className="sg-card__title" style={{ fontSize: "var(--text-md)", marginBottom: "var(--space-3)" }}>اشتراک‌گذاری</h3>
            <ArticleTools slug={post.slug} />
          </section>

          <section className="sg-glass sg-card">
            <h3 className="sg-card__title" style={{ fontSize: "var(--text-md)", marginBottom: "var(--space-2)" }}>درباره نویسنده</h3>
            <p className="sg-small sg-muted" style={{ margin: 0 }}>
              تحریریه TradeForce روش‌های تحلیل، اعتبارسنجی آماری و کنترل ریسک را مستند می‌کند تا تصمیم‌ها قابل حسابرسی باشند.
            </p>
          </section>
        </aside>
      </div>

      {relatedPosts.length > 0 && (
        <section className="sg-public-section" style={{ maxWidth: 900, marginInline: "auto" }}>
          <div className="sg-public-section__head">
            <h2>مقاله‌های مرتبط</h2>
            <Link href="/blog" className="sg-small">همه مقاله‌ها</Link>
          </div>
          <div className="sg-post-grid">
            {relatedPosts.map((p) => (
              <article key={p.slug} className="sg-glass sg-card sg-post-card">
                <Link href={`/blog/${p.slug}`} className="sg-post-card__media" aria-label={p.title}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={p.cover} alt={p.title} loading="lazy" />
                </Link>
                <span className="sg-badge sg-badge--info">{p.category}</span>
                <h3 className="sg-card__title">
                  <Link href={`/blog/${p.slug}`}>{p.title}</Link>
                </h3>
                <p className="sg-card__sub" style={{ margin: 0 }}>{p.description}</p>
                <div className="sg-post-card__meta">
                  <span>{p.dateLabel}</span>
                  <span>{faNum.format(p.readingMinutes)} دقیقه مطالعه</span>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}
    </PublicShell>
  );
}

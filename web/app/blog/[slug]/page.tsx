import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { PublicShell } from "@/components/PublicShell";
import { getPost, POSTS } from "@/lib/posts";
import { SITE_URL } from "@/lib/seo";

type Params = { slug: string };

export function generateStaticParams(): Params[] {
  return POSTS.map((post) => ({ slug: post.slug }));
}

export async function generateMetadata({ params }: { params: Promise<Params> }): Promise<Metadata> {
  const { slug } = await params;
  const post = getPost(slug);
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
  const post = getPost(slug);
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
  };
  const related = POSTS.filter((p) => p.slug !== post.slug).slice(0, 2);

  return (
    <PublicShell>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <article className="sg-public-article">
        <nav className="sg-small" aria-label="مسیر صفحه" style={{ display: "flex", gap: "var(--space-2)" }}>
          <Link href="/">خانه</Link>
          <span aria-hidden="true">/</span>
          <Link href="/blog">وبلاگ</Link>
          <span aria-hidden="true">/</span>
          <span>{post.category}</span>
        </nav>
        <header className="sg-glass sg-card sg-public-article__head">
          <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center", flexWrap: "wrap" }}>
            <span className="sg-badge sg-badge--info">{post.category}</span>
            <span className="sg-small">{post.dateLabel} · {post.readingMinutes} دقیقه مطالعه</span>
          </div>
          <h1>{post.title}</h1>
          <p className="sg-public-article__lead">{post.lead}</p>
        </header>
        <div className="sg-glass sg-card sg-public-article__body">
          {post.sections.map((section) => (
            <section key={section.heading}>
              <h2>{section.heading}</h2>
              {section.paragraphs.map((paragraph, idx) => (
                <p key={idx}>{paragraph}</p>
              ))}
            </section>
          ))}
        </div>
      </article>

      {related.length > 0 && (
        <section className="sg-public-section">
          <div className="sg-public-section__head">
            <h2>مقاله‌های مرتبط</h2>
            <Link href="/blog" className="sg-small">همه مقاله‌ها</Link>
          </div>
          <div className="sg-post-grid">
            {related.map((p) => (
              <article key={p.slug} className="sg-glass sg-card sg-post-card">
                <span className="sg-badge sg-badge--info">{p.category}</span>
                <h3 className="sg-card__title">
                  <Link href={`/blog/${p.slug}`}>{p.title}</Link>
                </h3>
                <p className="sg-card__sub" style={{ margin: 0 }}>{p.description}</p>
              </article>
            ))}
          </div>
        </section>
      )}
    </PublicShell>
  );
}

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

export default async function BlogPage() {
  const posts = await getAllPosts();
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
      <header className="sg-public-title">
        <p className="sg-hero__eyebrow">وبلاگ TradeForce</p>
        <h1>روش‌شناسی، اعتبارسنجی و زیرساخت تحلیل بازار</h1>
        <p className="sg-small">مقاله‌های کوتاه و کاربردی از اصول طراحی و تصمیم‌گیری در TradeForce.</p>
      </header>
      <div className="sg-post-grid">
        {posts.map((post) => (
          <article key={post.slug} className="sg-glass sg-card sg-post-card">
            <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center", flexWrap: "wrap" }}>
              <span className="sg-badge sg-badge--info">{post.category}</span>
              <span className="sg-small">{post.dateLabel} · {post.readingMinutes} دقیقه مطالعه</span>
            </div>
            <h2 className="sg-card__title">
              <Link href={`/blog/${post.slug}`}>{post.title}</Link>
            </h2>
            <p className="sg-card__sub" style={{ margin: 0 }}>{post.description}</p>
            <Link href={`/blog/${post.slug}`} className="sg-feature-card__more">ادامه مطلب ←</Link>
          </article>
        ))}
      </div>
    </PublicShell>
  );
}

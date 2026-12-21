import type { Metadata } from "next";
import Link from "next/link";
import { PublicShell } from "@/components/PublicShell";
import { getAllPosts } from "@/lib/content";
import { SITE_URL } from "@/lib/seo";

export const metadata: Metadata = {
  title: { absolute: "TradeForce — تحلیل بازار مبتنی بر شواهد" },
  description:
    "پلتفرم تحلیل چندبازاری کریپتو، طلا و سکه، بورس تهران و فارکس با سیگنال‌های مبتنی بر شواهد، اعتبارسنجی آماری، کنترل ریسک و وبلاگ تخصصی.",
  alternates: { canonical: "/" },
  openGraph: {
    type: "website",
    locale: "fa_IR",
    url: SITE_URL,
    siteName: "TradeForce",
    title: "TradeForce — تحلیل بازار مبتنی بر شواهد",
    description:
      "پلتفرم تحلیل چندبازاری با سیگنال‌های مبتنی بر شواهد، اعتبارسنجی آماری و کنترل ریسک سخت‌گیرانه.",
  },
};

const features = [
  { href: "/signals", title: "سیگنال‌ها و شواهد", text: "هر سیگنال با شواهد، اطمینان کالیبره و شرط ابطال؛ همراه نمودار کندلی چندبازاری." },
  { href: "/analysts", title: "امتیاز تحلیلگران", text: "سنجش شفاف عملکرد تحلیلگران و کانال‌ها با نرخ برد، Brier و Elo." },
  { href: "/risk", title: "مدیریت ریسک", text: "سقف ضرر ماهانه ۵٪، مصرف سقف و kill-switch سخت در موتور ریسک." },
  { href: "/crawler", title: "داده کرالر", text: "گروه‌ها و پگ‌های داده؛ پسیو برای متن و اکتیو برای استریم قیمت لحظه‌ای." },
  { href: "/analysis", title: "تسک‌های تحلیل", text: "پردازش سنگین داده مثل تحلیل احساس روی ۱۰۰ میلیون کامنت با کنترل کامل." },
  { href: "/journal", title: "ژورنال تصمیم", text: "ثبت دلیل تصمیم‌ها و بازخورد برای یادگیری مستمر و حسابرسی تصمیم." },
];

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const latest = (await getAllPosts()).slice(0, 3);
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: "TradeForce",
    url: SITE_URL,
    inLanguage: "fa-IR",
    description: "پلتفرم تحلیل چندبازاری مبتنی بر شواهد با اعتبارسنجی آماری و کنترل ریسک.",
  };

  return (
    <PublicShell>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />

      <section className="sg-hero sg-public-hero sg-rise">
        <div>
          <p className="sg-hero__eyebrow">TradeForce · تصمیم بدون شواهد ممنوع</p>
          <h1 className="sg-hero__title">تحلیل چندبازاری، اعتبارسنجی سخت، اجرای کنترل‌شده</h1>
          <p className="sg-hero__text">
            کریپتو، طلا و سکه، بورس تهران، فارکس و سهام جهانی را با سیگنال‌های دارای شواهد و شرط ابطال، امتیازدهی تحلیلگران و سقف ضرر ماهانه ۵٪ پایش کن.
          </p>
          <div className="sg-public-hero__actions">
            <Link href="/overview" className="sg-btn sg-btn--primary">ورود به داشبورد</Link>
            <Link href="/blog" className="sg-btn sg-btn--glass">مطالعه وبلاگ</Link>
          </div>
        </div>
        <div className="sg-hero__badge">
          <span className="sg-dot" />
          سقف ضرر ۵٪ ماهانه · شواهد + شرط ابطال
        </div>
      </section>

      <section className="sg-public-section">
        <div className="sg-public-section__head">
          <h2>بخش‌های داشبورد</h2>
          <p className="sg-small">هر بخش صفحه مستقل خودش را دارد و مستقیم قابل اشتراک است.</p>
        </div>
        <div className="sg-feature-grid">
          {features.map((f) => (
            <Link key={f.href} href={f.href} className="sg-glass sg-card sg-card--interactive sg-feature-card">
              <h3 className="sg-card__title">{f.title}</h3>
              <p className="sg-card__sub" style={{ margin: 0 }}>{f.text}</p>
              <span className="sg-feature-card__more">مشاهده بخش ←</span>
            </Link>
          ))}
        </div>
      </section>

      <section className="sg-public-section">
        <div className="sg-public-section__head">
          <h2>تازه‌های وبلاگ</h2>
          <Link href="/blog" className="sg-small">همه مقاله‌ها</Link>
        </div>
        <div className="sg-post-grid">
          {latest.map((post) => (
            <article key={post.slug} className="sg-glass sg-card sg-post-card">
              <Link href={`/blog/${post.slug}`} className="sg-post-card__media" aria-label={post.title}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={post.cover} alt={post.title} loading="lazy" />
              </Link>
              <span className="sg-badge sg-badge--info">{post.category}</span>
              <h3 className="sg-card__title">
                <Link href={`/blog/${post.slug}`}>{post.title}</Link>
              </h3>
              <p className="sg-card__sub" style={{ margin: 0 }}>{post.description}</p>
              <p className="sg-small sg-post-card__meta">{post.dateLabel} · {post.readingMinutes} دقیقه مطالعه</p>
            </article>
          ))}
        </div>
      </section>
    </PublicShell>
  );
}

import { POSTS, type Post } from "@/lib/posts";

export type PublicPost = {
  id: string;
  title: string;
  slug: string;
  category: string;
  body: string;
  created_at: string;
  author_name?: string;
  cover_url?: string;
  comments?: number;
};

const COVER_POOL = [
  "/blog/evidence-based-signals.svg",
  "/blog/overfitting-validation.svg",
  "/blog/risk-shield.svg",
  "/blog/crawler-data.svg",
];

export function fallbackCover(slug: string): string {
  let hash = 0;
  for (let i = 0; i < slug.length; i += 1) hash = (hash * 31 + slug.charCodeAt(i)) >>> 0;
  return COVER_POOL[hash % COVER_POOL.length];
}

function apiBase(): string {
  return process.env.API_INTERNAL_URL || "http://localhost:8000";
}

const faDate = new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium" });

function toPost(raw: PublicPost): Post {
  const paragraphs = raw.body
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter(Boolean);
  const lead = paragraphs[0] || raw.body.slice(0, 180);
  const description = lead.length > 180 ? `${lead.slice(0, 177)}…` : lead;
  const words = raw.body.trim().split(/\s+/).length;
  return {
    slug: raw.slug,
    title: raw.title,
    description,
    date: raw.created_at.slice(0, 10),
    dateLabel: faDate.format(new Date(raw.created_at)),
    readingMinutes: Math.max(1, Math.round(words / 200)),
    category: raw.category || "تحلیل",
    cover: raw.cover_url || fallbackCover(raw.slug),
    comments: raw.comments ?? 0,
    lead,
    sections: paragraphs.length > 1
      ? [{ heading: "متن کامل", paragraphs: paragraphs.slice(1) }]
      : [{ heading: "متن کامل", paragraphs }],
  };
}

export async function fetchPublicPosts(): Promise<Post[]> {
  try {
    const res = await fetch(`${apiBase()}/content/blog`, { cache: "no-store" });
    if (!res.ok) return [];
    const rows = (await res.json()) as PublicPost[];
    return rows.map(toPost);
  } catch {
    return [];
  }
}

export async function fetchPublicPost(slug: string): Promise<Post | null> {
  try {
    const res = await fetch(`${apiBase()}/content/blog/${encodeURIComponent(slug)}`, { cache: "no-store" });
    if (!res.ok) return null;
    return toPost((await res.json()) as PublicPost);
  } catch {
    return null;
  }
}

export async function getCommentCounts(): Promise<Record<string, number>> {
  try {
    const res = await fetch(`${apiBase()}/content/blog-comments/counts`, { cache: "no-store" });
    if (!res.ok) return {};
    return (await res.json()) as Record<string, number>;
  } catch {
    return {};
  }
}

export async function getAllPosts(): Promise<Post[]> {
  const [dynamicPosts, counts] = await Promise.all([fetchPublicPosts(), getCommentCounts()]);
  const slugs = new Set(POSTS.map((post) => post.slug));
  const merged = [...POSTS, ...dynamicPosts.filter((post) => !slugs.has(post.slug))].map((post) => ({
    ...post,
    comments: counts[post.slug] ?? post.comments ?? 0,
  }));
  return merged.sort((a, b) => (a.date < b.date ? 1 : -1));
}

export async function getAnyPost(slug: string): Promise<Post | null> {
  const staticPost = POSTS.find((post) => post.slug === slug);
  if (staticPost) {
    const counts = await getCommentCounts();
    return { ...staticPost, comments: counts[slug] ?? 0 };
  }
  return fetchPublicPost(slug);
}

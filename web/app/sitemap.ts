import type { MetadataRoute } from "next";
import { POSTS } from "@/lib/posts";
import { SITE_URL } from "@/lib/seo";
import { TABS } from "@/lib/tabs";

export default function sitemap(): MetadataRoute.Sitemap {
  const now = new Date();
  const privateSections = new Set(["admin", "feed"]);
  const dashboard = TABS.filter((tab) => !privateSections.has(tab.id)).map((tab) => ({
    url: `${SITE_URL}${tab.path}`,
    lastModified: now,
    changeFrequency: "daily" as const,
    priority: tab.path === "/overview" ? 0.9 : 0.7,
  }));
  const posts = POSTS.map((post) => ({
    url: `${SITE_URL}/blog/${post.slug}`,
    lastModified: new Date(post.date),
    changeFrequency: "monthly" as const,
    priority: 0.8,
  }));
  return [
    { url: SITE_URL, lastModified: now, changeFrequency: "daily" as const, priority: 1 },
    { url: `${SITE_URL}/blog`, lastModified: now, changeFrequency: "weekly" as const, priority: 0.8 },
    ...posts,
    ...dashboard,
  ];
}

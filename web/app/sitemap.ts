import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/seo";
import { TABS } from "@/lib/tabs";

export default function sitemap(): MetadataRoute.Sitemap {
  return TABS.map((tab) => ({
    url: `${SITE_URL}${tab.path}`,
    lastModified: new Date(),
    changeFrequency: "daily",
    priority: tab.path === "/" ? 1 : 0.8,
  }));
}

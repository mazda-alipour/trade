import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("crawler");

export default function CrawlerPage() {
  return <Dashboard activeTab="crawler" />;
}

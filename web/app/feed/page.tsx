import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("feed");

export default function FeedPage() {
  return <Dashboard activeTab="feed" />;
}

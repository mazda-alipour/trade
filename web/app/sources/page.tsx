import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("sources");

export default function SourcesPage() {
  return <Dashboard activeTab="sources" />;
}

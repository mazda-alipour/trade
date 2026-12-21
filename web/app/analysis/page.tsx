import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("analysis");

export default function AnalysisPage() {
  return <Dashboard activeTab="analysis" />;
}

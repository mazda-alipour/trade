import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("risk");

export default function RiskPage() {
  return <Dashboard activeTab="risk" />;
}

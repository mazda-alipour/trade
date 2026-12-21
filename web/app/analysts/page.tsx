import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("analysts");

export default function AnalystsPage() {
  return <Dashboard activeTab="analysts" />;
}

import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("journal");

export default function JournalPage() {
  return <Dashboard activeTab="journal" />;
}

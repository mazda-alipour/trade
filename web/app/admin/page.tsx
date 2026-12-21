import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = { ...tabMetadata("admin"), robots: { index: false, follow: false } };

export default function AdminPage() {
  return <Dashboard activeTab="admin" />;
}

import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = { ...tabMetadata("settings"), robots: { index: false, follow: false } };

export default function SettingsPage() {
  return <Dashboard activeTab="settings" />;
}

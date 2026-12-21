import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("plans");

export default function PlansPage() {
  return <Dashboard activeTab="plans" />;
}

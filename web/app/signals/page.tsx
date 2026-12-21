import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";
import { tabMetadata } from "@/lib/seo";

export const metadata: Metadata = tabMetadata("signals");

export default function SignalsPage() {
  return <Dashboard activeTab="signals" />;
}

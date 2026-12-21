import type { Metadata } from "next";
import { LoginForm } from "@/components/LoginForm";
import { PublicShell } from "@/components/PublicShell";

export const metadata: Metadata = {
  title: "ورود",
  description: "ورود به TradeForce با شماره موبایل یا حساب گوگل.",
  robots: { index: false, follow: false },
};

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const { next } = await searchParams;
  return (
    <PublicShell>
      <LoginForm next={next || "/overview"} />
    </PublicShell>
  );
}

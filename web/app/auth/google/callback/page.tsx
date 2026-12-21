import type { Metadata } from "next";
import { Suspense } from "react";
import { GoogleCallbackClient } from "@/components/GoogleCallbackClient";
import { PublicShell } from "@/components/PublicShell";

export const metadata: Metadata = {
  title: "ورود با گوگل",
  robots: { index: false, follow: false },
};

export default function GoogleCallbackPage() {
  return (
    <PublicShell>
      <Suspense
        fallback={
          <div className="sg-auth sg-glass sg-card" dir="rtl">
            <h1>در حال تکمیل ورود با گوگل…</h1>
          </div>
        }
      >
        <GoogleCallbackClient />
      </Suspense>
    </PublicShell>
  );
}

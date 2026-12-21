"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { authApi, saveSession, safeNext } from "@/lib/auth";

export function GoogleCallbackClient() {
  const params = useSearchParams();
  const [error, setError] = useState("");
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const googleError = params.get("error");
    const code = params.get("code") || "";
    const state = params.get("state") || "";
    if (googleError) {
      setError(googleError === "access_denied" ? "ورود با گوگل لغو شد." : `گوگل خطا برگرداند: ${googleError}`);
      return;
    }
    if (!code || !state) {
      setError("پاسخ گوگل ناقص است.");
      return;
    }
    authApi
      .googleExchange(code, state)
      .then((res) => {
        saveSession(res.access_token, res.user);
        window.location.replace(safeNext(res.next));
      })
      .catch((e) => setError(e instanceof Error ? e.message : "ورود با گوگل ناموفق بود"));
  }, [params]);

  return (
    <div className="sg-auth sg-glass sg-card" dir="rtl">
      {error ? (
        <>
          <h1>ورود با گوگل انجام نشد</h1>
          <p className="sg-small sg-auth__error" role="alert">{error}</p>
          <Link className="sg-btn sg-btn--glass" href="/login?next=/overview">تلاش دوباره</Link>
        </>
      ) : (
        <>
          <h1>در حال تکمیل ورود با گوگل…</h1>
          <p className="sg-small">لطفاً چند لحظه صبر کنید.</p>
        </>
      )}
    </div>
  );
}

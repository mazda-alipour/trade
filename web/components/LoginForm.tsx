"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { authApi, saveSession, safeNext, type AuthConfig } from "@/lib/auth";

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
      <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5a5.6 5.6 0 0 1-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.8Z" />
      <path fill="#34A853" d="M12 24c3.2 0 6-.9 7.9-2.9l-3.9-3c-1.1.7-2.4 1.2-4 1.2-3.1 0-5.7-2.1-6.6-4.9H1.4v3.1A12 12 0 0 0 12 24Z" />
      <path fill="#FBBC05" d="M5.4 14.4a7.2 7.2 0 0 1 0-4.8V6.5H1.4a12 12 0 0 0 0 10.9l4-3Z" />
      <path fill="#EA4335" d="M12 4.8c1.8 0 3.4.6 4.6 1.8l3.4-3.4A11.5 11.5 0 0 0 12 0 12 12 0 0 0 1.4 6.5l4 3.1C6.3 6.9 8.9 4.8 12 4.8Z" />
    </svg>
  );
}

export function LoginForm({ next }: { next: string }) {
  const target = safeNext(next);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"phone" | "code">("phone");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    authApi
      .config()
      .then(setConfig)
      .catch(() =>
        setConfig({ phone_enabled: false, google_enabled: false, public_app_url: "", roles: [], all_sections: [], sections: [], user: null })
      );
  }, []);

  async function sendOtp() {
    setBusy(true);
    setError("");
    try {
      const res = await authApi.requestOtp(phone);
      setStep("code");
      setNotice(`کد تایید ارسال شد؛ اعتبار ${res.expires_in} ثانیه.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "ارسال کد ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    setBusy(true);
    setError("");
    try {
      const res = await authApi.verifyOtp(phone, code);
      saveSession(res.access_token, res.user);
      window.location.replace(target);
    } catch (e) {
      setError(e instanceof Error ? e.message : "کد تایید نامعتبر است");
      setBusy(false);
    }
  }

  async function googleLogin() {
    setBusy(true);
    setError("");
    try {
      const { url } = await authApi.googleUrl(target);
      window.location.href = url;
    } catch (e) {
      setError(e instanceof Error ? e.message : "ورود با گوگل فعال نیست");
      setBusy(false);
    }
  }

  return (
    <div className="sg-auth sg-glass sg-card" dir="rtl">
      <div className="sg-auth__head">
        <h1>ورود به TradeForce</h1>
        <p className="sg-small">با شماره موبایل یا حساب گوگل وارد شوید.</p>
      </div>

      {step === "phone" ? (
        <form
          className="sg-auth__form"
          onSubmit={(e) => {
            e.preventDefault();
            void sendOtp();
          }}
        >
          <label className="sg-small" htmlFor="login-phone">شماره موبایل</label>
          <input
            id="login-phone"
            className="sg-input"
            dir="ltr"
            inputMode="tel"
            autoComplete="tel"
            placeholder="09123456789"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            disabled={busy || config?.phone_enabled === false}
            required
          />
          <button
            type="submit"
            className="sg-btn sg-btn--primary"
            disabled={busy || !phone || config?.phone_enabled === false}
          >
            {busy ? "در حال ارسال…" : "ارسال کد تایید"}
          </button>
          {config && !config.phone_enabled && (
            <p className="sg-small sg-auth__error">ورود با پیامک روی سرور پیکربندی نشده است.</p>
          )}
        </form>
      ) : (
        <form
          className="sg-auth__form"
          onSubmit={(e) => {
            e.preventDefault();
            void verify();
          }}
        >
          <label className="sg-small" htmlFor="login-code">کد ۶ رقمی پیامک‌شده</label>
          <input
            id="login-code"
            className="sg-input"
            dir="ltr"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            placeholder="******"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            disabled={busy}
            required
          />
          <button type="submit" className="sg-btn sg-btn--primary" disabled={busy || code.length !== 6}>
            {busy ? "در حال بررسی…" : "ورود"}
          </button>
          <button
            type="button"
            className="sg-btn sg-btn--glass sg-btn--sm"
            onClick={() => {
              setStep("phone");
              setCode("");
              setNotice("");
              setError("");
            }}
            disabled={busy}
          >
            تغییر شماره / ارسال مجدد
          </button>
        </form>
      )}

      {notice && step === "code" && <p className="sg-small sg-auth__notice">{notice}</p>}
      {error && <p className="sg-small sg-auth__error" role="alert">{error}</p>}

      <div className="sg-auth__divider"><span>یا</span></div>

      <button
        type="button"
        className="sg-btn sg-btn--glass sg-auth__google"
        onClick={() => void googleLogin()}
        disabled={busy || !config?.google_enabled}
      >
        <GoogleIcon />
        <span>{config?.google_enabled === false ? "ورود با گوگل پیکربندی نشده" : "ورود با گوگل"}</span>
      </button>

      <p className="sg-small sg-auth__back">
        <Link href="/">بازگشت به صفحه خانه</Link>
      </p>
    </div>
  );
}

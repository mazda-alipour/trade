"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { ThemeToggle } from "@/components/ThemeToggle";
import { BrandMark } from "@/components/BrandMark";
import { UserAvatar } from "@/components/UserAvatar";
import { authApi, getUser, type AuthUser } from "@/lib/auth";

const links = [
  { href: "/", label: "خانه" },
  { href: "/blog", label: "وبلاگ" },
  { href: "/overview", label: "داشبورد" },
];

export function PublicShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [user, setUser] = useState<AuthUser | null>(null);
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`));

  useEffect(() => {
    setUser(getUser());
  }, [pathname]);

  async function logout() {
    await authApi.logout();
    setUser(null);
  }

  return (
    <div className="sg-public">
      <header className="sg-public__header sg-glass">
        <Link href="/" className="sg-brand" aria-label="TradeForce خانه">
          <span className="sg-tile" aria-hidden="true">
            <BrandMark />
          </span>
          <span>
            <span className="sg-brand__name">TradeForce</span>
            <span className="sg-brand__sub" style={{ display: "block" }}>تحلیل بازار مبتنی بر شواهد</span>
          </span>
        </Link>
        <nav className="sg-public__nav" aria-label="ناوبری اصلی">
          {links.map((link) => (
            <Link key={link.href} href={link.href} aria-current={isActive(link.href) ? "page" : undefined}>
              {link.label}
            </Link>
          ))}
          {user ? (
            <>
              <span className="sg-public__user sg-user-chip" title={user.email || user.phone || ""}>
                <UserAvatar user={user} size={26} />
                <span className="sg-public__user">{user.name || user.email || user.phone}</span>
              </span>
              <button type="button" className="sg-public__logout" onClick={() => void logout()}>
                خروج
              </button>
            </>
          ) : (
            <Link href={`/login?next=${encodeURIComponent(pathname === "/login" ? "/overview" : pathname)}`}>
              ورود
            </Link>
          )}
          <ThemeToggle />
        </nav>
      </header>
      <main className="sg-public__main">{children}</main>
      <footer className="sg-public__footer sg-small">
        <span>TradeForce · ابزار خصوصی تحلیل بازار</span>
        <span style={{ display: "flex", gap: "var(--space-4)" }}>
          <Link href="/blog">وبلاگ</Link>
          <Link href="/overview">داشبورد</Link>
          <Link href="/signals">سیگنال‌ها</Link>
        </span>
      </footer>
    </div>
  );
}

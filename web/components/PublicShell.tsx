"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ThemeToggle } from "@/components/ThemeToggle";

const links = [
  { href: "/", label: "خانه" },
  { href: "/blog", label: "وبلاگ" },
  { href: "/overview", label: "داشبورد" },
];

export function PublicShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`));

  return (
    <div className="sg-public">
      <header className="sg-public__header sg-glass">
        <Link href="/" className="sg-brand" aria-label="TradeForce خانه">
          <span className="sg-tile" aria-hidden="true">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 17l5-6 4 3 5-7 4 4" />
              <path d="M3 21h18" />
            </svg>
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

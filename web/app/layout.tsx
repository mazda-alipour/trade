import type { Metadata, Viewport } from "next";
import { Vazirmatn } from "next/font/google";
import "./globals.css";

const vazirmatn = Vazirmatn({
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
  variable: "--font-vazirmatn",
});

const siteUrl = "https://tradeforce.ir";
const siteTitle = "TradeForce — داشبورد تحلیل بازار";
const siteDescription =
  "تحلیل چندبازاری کریپتو، طلا و سکه، بورس تهران و فارکس با سیگنال‌های مبتنی بر شواهد، امتیازدهی تحلیلگران، مدیریت ریسک و کنترل ضرر ماهانه.";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: { default: siteTitle, template: "%s | TradeForce" },
  description: siteDescription,
  applicationName: "TradeForce",
  keywords: [
    "تحلیل بازار",
    "سیگنال کریپتو",
    "طلا و سکه",
    "بورس تهران",
    "تحلیل تکنیکال",
    "مدیریت ریسک",
    "امتیازدهی تحلیلگران",
    "TradeForce",
  ],
  alternates: { canonical: "/" },
  openGraph: {
    type: "website",
    locale: "fa_IR",
    url: siteUrl,
    siteName: "TradeForce",
    title: siteTitle,
    description: siteDescription,
  },
  twitter: {
    card: "summary",
    title: siteTitle,
    description: siteDescription,
  },
  robots: {
    index: true,
    follow: true,
    googleBot: { index: true, follow: true, "max-image-preview": "large", "max-snippet": -1 },
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f3f6fb" },
    { media: "(prefers-color-scheme: dark)", color: "#0b1020" },
  ],
};

const themeScript = `
(function () {
  try {
    var saved = localStorage.getItem('tf-theme');
    var theme = saved || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    document.documentElement.setAttribute('data-theme', theme);
  } catch (e) {}
})();
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fa" dir="rtl" suppressHydrationWarning className={vazirmatn.variable}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <div className="sg-blobs" aria-hidden="true">
          <i />
        </div>
        <div className="sg-app">{children}</div>
      </body>
    </html>
  );
}

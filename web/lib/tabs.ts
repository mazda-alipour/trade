export type TabId = "overview" | "signals" | "analysts" | "risk" | "journal" | "crawler" | "analysis";

export type Tab = {
  id: TabId;
  path: string;
  label: string;
  title: string;
  sub: string;
  icon: string;
  description: string;
};

export const TABS: Tab[] = [
  {
    id: "overview",
    path: "/overview",
    label: "نمای کلی",
    title: "نمای کلی بازار",
    sub: "داشبورد market-agnostic",
    icon: "grid",
    description: "نمای کلی داشبورد TradeForce؛ وضعیت سیستم، آمار بازار و دسترسی سریع به سیگنال‌ها، تحلیلگران، ریسک و داده کرالر.",
  },
  {
    id: "signals",
    path: "/signals",
    label: "سیگنال‌ها",
    title: "سیگنال‌ها و شواهد",
    sub: "نمودار قیمت و کارت‌های سیگنال",
    icon: "spark",
    description: "سیگنال‌های چندبازاری با شواهد، اطمینان و شرط ابطال همراه نمودار کندلی کریپتو، طلا، بورس تهران و فارکس.",
  },
  {
    id: "analysts",
    path: "/analysts",
    label: "تحلیلگران",
    title: "امتیاز تحلیلگران",
    sub: "نرخ برد، Brier و Elo",
    icon: "users",
    description: "امتیازدهی شفاف و قابل بازتولید تحلیلگران و کانال‌ها بر اساس نرخ برد، Brier و Elo.",
  },
  {
    id: "risk",
    path: "/risk",
    label: "ریسک و kill-switch",
    title: "کنترل ریسک",
    sub: "قانون سخت در risk engine",
    icon: "shield",
    description: "کنترل ریسک سخت‌گیرانه با سقف ضرر ماهانه ۵٪، مصرف سقف و kill-switch اضطراری.",
  },
  {
    id: "journal",
    path: "/journal",
    label: "ژورنال",
    title: "ژورنال تصمیم",
    sub: "ثبت دلیل تصمیم‌ها و بازخورد",
    icon: "book",
    description: "ژورنال تصمیم و بازخورد برای ثبت دلیل هر تصمیم و پیگیری یادداشت‌های معاملاتی.",
  },
  {
    id: "crawler",
    path: "/crawler",
    label: "داده کرالر",
    title: "مدیریت داده کرالر",
    sub: "گروه‌های داده و پگ‌ها",
    icon: "plug",
    description: "مدیریت گروه‌های داده و پگ‌های کرالر؛ حالت پسیو برای تحویل داده و حالت اکتیو برای استریم قیمت لحظه‌ای.",
  },
  {
    id: "analysis",
    path: "/analysis",
    label: "تسک‌های تحلیل",
    title: "مدیریت تسک‌های تحلیل",
    sub: "وضعیت، پیشرفت و کنترل اجرا",
    icon: "layers",
    description: "مدیریت تسک‌های سنگین تحلیل داده مانند تحلیل احساس روی میلیون‌ها کامنت با وضعیت، پیشرفت و کنترل اجرا.",
  },
];

export function getTab(id: TabId): Tab {
  const tab = TABS.find((t) => t.id === id);
  if (!tab) throw new Error(`Unknown tab: ${id}`);
  return tab;
}

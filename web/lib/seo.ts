import type { Metadata } from "next";
import { getTab, type TabId } from "./tabs";

export const SITE_URL = "https://tradeforce.ir";

export function tabMetadata(id: TabId): Metadata {
  const tab = getTab(id);
  const isRoot = tab.path === "/";
  const url = `${SITE_URL}${tab.path}`;
  const title = isRoot ? "TradeForce — داشبورد تحلیل بازار" : tab.title;
  return {
    title: isRoot ? { absolute: title } : title,
    description: tab.description,
    alternates: { canonical: tab.path },
    openGraph: {
      type: "website",
      locale: "fa_IR",
      url,
      siteName: "TradeForce",
      title,
      description: tab.description,
    },
    twitter: {
      card: "summary",
      title,
      description: tab.description,
    },
  };
}

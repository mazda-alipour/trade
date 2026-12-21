"use client";

import { useEffect, useState } from "react";

export function ArticleTools({ slug }: { slug: string }) {
  const [progress, setProgress] = useState(0);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const onScroll = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      setProgress(max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  async function copyLink() {
    try {
      const url = `${window.location.origin}/blog/${slug}`;
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  async function share() {
    const url = `${window.location.origin}/blog/${slug}`;
    if (typeof navigator !== "undefined" && navigator.share) {
      try {
        await navigator.share({ title: document.title, url });
        return;
      } catch {
        /* user cancelled */
      }
    }
    await copyLink();
  }

  return (
    <>
      <div className="sg-reading-progress" aria-hidden="true">
        <span style={{ width: `${progress}%` }} />
      </div>
      <div className="sg-share-row">
        <button type="button" className="sg-btn sg-btn--glass sg-btn--sm" onClick={() => void share()}>
          اشتراک‌گذاری
        </button>
        <button type="button" className="sg-btn sg-btn--glass sg-btn--sm" onClick={() => void copyLink()}>
          {copied ? "لینک کپی شد" : "کپی لینک"}
        </button>
      </div>
    </>
  );
}

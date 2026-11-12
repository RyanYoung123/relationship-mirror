"use client";

import { useEffect } from "react";
import type { AnchorMatch } from "@/lib/types";

interface AnchorDrawerProps {
  match: AnchorMatch;
  onClose: () => void;
}

export default function AnchorDrawer({ match, onClose }: AnchorDrawerProps) {
  useEffect(() => {
    function handleKey(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [onClose]);

  const anchor = match.anchor;
  if (anchor.license_status !== "licensed") {
    return null;
  }

  const year = anchor.published_at.slice(0, 4);

  return (
    <div className="anchor-layer">
      <div
        className="anchor-backdrop"
        data-testid="anchor-backdrop"
        onClick={onClose}
        aria-hidden="true"
      />
      <section
        className="anchor-drawer"
        data-testid="anchor-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="真实经历"
      >
        <p className="eyebrow">真实经历</p>
        <blockquote className="anchor-excerpt">{anchor.excerpt}</blockquote>

        <div className="anchor-meta">
          <span>@{anchor.author}</span>
          <span>发布于 {anchor.published_at}</span>
          <span>{anchor.upvotes} 赞同</span>
        </div>

        <p className="anchor-license">已授权引用</p>
        <p className="anchor-attribution">
          {`这是 @${anchor.author} 在 ${year} 年记录的真实经历，不是 AI 的推演`}
        </p>

        <div className="anchor-actions">
          <a
            className="secondary"
            href={anchor.source_url}
            target="_blank"
            rel="noopener noreferrer"
          >
            去原帖看看
          </a>
          <button
            type="button"
            className="secondary"
            disabled={!anchor.consultation_open}
          >
            向本人提问
          </button>
        </div>
      </section>
    </div>
  );
}

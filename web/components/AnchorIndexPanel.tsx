"use client";

import { useEffect } from "react";
import { sceneTagsForKeywords } from "@/lib/anchorTags";
import { openInNewTab } from "@/lib/external";
import type { AnchorIndex } from "@/lib/types";

interface AnchorIndexPanelProps {
  indexes: AnchorIndex[];
  keywords: string[];
  onClose: () => void;
}

export default function AnchorIndexPanel({
  indexes,
  keywords,
  onClose,
}: AnchorIndexPanelProps) {
  const tags = sceneTagsForKeywords(keywords);

  useEffect(() => {
    function handleKey(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [onClose]);

  return (
    <div className="anchor-index-layer">
      <div
        className="anchor-index-backdrop"
        data-testid="anchor-index-backdrop"
        onClick={onClose}
        aria-hidden="true"
      />
      <section
        className="anchor-index-panel"
        data-testid="anchor-index-panel"
        role="dialog"
        aria-modal="true"
        aria-label="真实经历索引"
      >
        <p className="eyebrow">真实经历索引</p>
        <h2>有人走过类似的路</h2>
        <p className="anchor-index-note">
          这里只展示索引，完整内容请去知乎原帖查看。
        </p>

        <ul className="anchor-index-list">
          {indexes.map((index, position) => (
            <li
              className="anchor-index-card"
              data-testid={`anchor-index-card-${position}`}
              key={index.answer_url}
            >
              <p
                className="anchor-index-author"
                data-testid="anchor-index-author"
              >
                @{index.author_name}
              </p>
              <p
                className="anchor-index-title"
                data-testid="anchor-index-title"
              >
                《{index.question_title}》
              </p>

              {tags.length > 0 ? (
                <div
                  className="anchor-index-tags"
                  data-testid="anchor-index-tags"
                >
                  {tags.map((tag) => (
                    <span className="anchor-index-tag" key={tag}>
                      {tag}
                    </span>
                  ))}
                </div>
              ) : null}

              <button
                type="button"
                className="primary"
                data-testid="anchor-index-open"
                onClick={() => openInNewTab(index.answer_url)}
              >
                去知乎看看完整经历
                <span
                  className="anchor-external-icon"
                  data-testid="anchor-external-icon"
                  aria-hidden="true"
                >
                  ↗
                </span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

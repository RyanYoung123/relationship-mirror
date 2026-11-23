"use client";

import { useState } from "react";
import ActionCard from "@/components/ActionCard";
import AnchorIndexPanel from "@/components/AnchorIndexPanel";
import FactList from "@/components/FactList";
import PerspectiveCard from "@/components/PerspectiveCard";
import { fallbackMessage, zhihuSearchUrl } from "@/lib/anchorTags";
import { openInNewTab } from "@/lib/external";
import type { OkResponse } from "@/lib/types";

export default function AnalysisResult({ data }: { data: OkResponse }) {
  const [highlightedIds, setHighlightedIds] = useState<Set<string>>(new Set());
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [indexPanelOpen, setIndexPanelOpen] = useState(false);

  const indexes = data.anchor_indexes ?? [];
  const keywords = data.anchor_keywords ?? [];
  const usedKeyword = data.used_keyword?.trim() ?? "";

  function selectPerspective(id: string): void {
    const perspective = data.perspectives.find((item) => item.id === id);
    setSelectedId(id);
    setHighlightedIds(new Set(perspective?.evidence_ids ?? []));
  }

  return (
    <section data-testid="result-view" aria-live="polite">
      <h1 tabIndex={-1} data-testid="result-heading">
        分析结果
      </h1>
      <p className="lede">
        左边是事实，右边是基于事实的推演。点击任一视角，可以查看它引用了哪些事实。
      </p>

      <div className="result-grid">
        <section className="panel">
          <h2>事实</h2>
          <FactList facts={data.facts} highlightedIds={highlightedIds} />
        </section>

        <section className="panel">
          <h2>替代视角</h2>
          <div className="perspective-list" data-testid="perspectives-list">
            {data.perspectives.map((perspective) => (
              <PerspectiveCard
                key={perspective.id}
                perspective={perspective}
                selected={selectedId === perspective.id}
                onSelect={selectPerspective}
              />
            ))}
          </div>
        </section>
      </div>

      <ActionCard action={data.action} />

      <div className="anchor-index-entry">
        {indexes.length > 0 ? (
          <>
            <button
              type="button"
              className="anchor-index-trigger"
              data-testid="anchor-index-trigger"
              onClick={() => setIndexPanelOpen(true)}
            >
              有人走过类似的路
            </button>

            {indexPanelOpen ? (
              <AnchorIndexPanel
                indexes={indexes}
                keywords={keywords}
                onClose={() => setIndexPanelOpen(false)}
              />
            ) : null}
          </>
        ) : usedKeyword ? (
          <button
            type="button"
            className="anchor-index-fallback"
            data-testid="anchor-index-fallback"
            onClick={() => openInNewTab(zhihuSearchUrl(usedKeyword))}
          >
            {fallbackMessage(usedKeyword)}
          </button>
        ) : (
          <p className="anchor-index-empty" data-testid="anchor-index-empty">
            暂时没有找到完全匹配的经历。
          </p>
        )}
      </div>
    </section>
  );
}

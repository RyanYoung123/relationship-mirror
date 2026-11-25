"use client";

import { useState } from "react";
import ActionCard from "@/components/ActionCard";
import AnchorIndexPanel from "@/components/AnchorIndexPanel";
import FactList from "@/components/FactList";
import PerspectiveCard from "@/components/PerspectiveCard";
import RelationshipPicker from "@/components/RelationshipPicker";
import { fallbackMessage, zhihuSearchUrl } from "@/lib/anchorTags";
import { openInNewTab } from "@/lib/external";
import type { OkResponse, RelationshipContextInput } from "@/lib/types";

interface AnalysisResultProps {
  data: OkResponse;
  onRematch?: (context: RelationshipContextInput) => Promise<void>;
}

export default function AnalysisResult({
  data,
  onRematch,
}: AnalysisResultProps) {
  const [highlightedIds, setHighlightedIds] = useState<Set<string>>(new Set());
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [indexPanelOpen, setIndexPanelOpen] = useState(false);
  const [relationshipOpen, setRelationshipOpen] = useState(false);
  const [rematchBusy, setRematchBusy] = useState(false);
  const [rematchError, setRematchError] = useState<string | null>(null);

  const indexes = data.anchor_indexes ?? [];
  const keywords = data.anchor_keywords ?? [];
  const usedKeyword = data.used_keyword?.trim() ?? "";
  const anchorStatus = data.anchor_status ?? "no_match";

  async function handleRematch(context: RelationshipContextInput): Promise<void> {
    if (!onRematch) {
      return;
    }
    setRematchBusy(true);
    setRematchError(null);
    try {
      await onRematch(context);
      setRelationshipOpen(false);
    } catch {
      setRematchError("重新匹配失败，请稍后重试。");
    } finally {
      setRematchBusy(false);
    }
  }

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
        {relationshipOpen ? (
          <>
            <RelationshipPicker
              message="修改关系后，只会重新匹配锚点，不会重新分析。"
              submitLabel="重新匹配锚点"
              busy={rematchBusy}
              onSubmit={(context) => {
                void handleRematch(context);
              }}
              onCancel={() => setRelationshipOpen(false)}
            />
            {rematchError ? (
              <p className="notice" data-testid="rematch-error" role="alert">
                {rematchError}
              </p>
            ) : null}
          </>
        ) : (
          <>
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
            ) : anchorStatus === "needs_relationship" ? (
              <div className="anchor-relationship-needed">
                <p className="anchor-index-empty">
                  先补充关系，才能判断哪条经历与你的处境真正相似。
                </p>
                <button
                  type="button"
                  className="anchor-index-trigger"
                  data-testid="anchor-relationship-prompt"
                  onClick={() => setRelationshipOpen(true)}
                >
                  补充关系后再匹配
                </button>
              </div>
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

            {anchorStatus !== "needs_relationship" ? (
              <button
                type="button"
                className="anchor-relationship-edit"
                data-testid="anchor-relationship-edit"
                onClick={() => setRelationshipOpen(true)}
                disabled={!onRematch}
              >
                关系不对？修改
              </button>
            ) : null}
          </>
        )}
      </div>
    </section>
  );
}

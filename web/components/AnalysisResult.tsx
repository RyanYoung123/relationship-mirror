"use client";

import { useState } from "react";
import ActionCard from "@/components/ActionCard";
import AnchorDrawer from "@/components/AnchorDrawer";
import FactList from "@/components/FactList";
import PerspectiveCard from "@/components/PerspectiveCard";
import type { AnchorMatch, OkResponse } from "@/lib/types";

export default function AnalysisResult({ data }: { data: OkResponse }) {
  const [highlightedIds, setHighlightedIds] = useState<Set<string>>(new Set());
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [openAnchor, setOpenAnchor] = useState<AnchorMatch | null>(null);

  const anchorsByPerspective = new Map(
    data.anchors
      .filter((match) => match.anchor.license_status === "licensed")
      .map((match) => [match.perspective_id, match]),
  );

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
                anchor={anchorsByPerspective.get(perspective.id)}
                onSelect={selectPerspective}
                onOpenAnchor={setOpenAnchor}
              />
            ))}
          </div>
        </section>
      </div>

      <ActionCard action={data.action} />

      {openAnchor ? (
        <AnchorDrawer
          match={openAnchor}
          onClose={() => setOpenAnchor(null)}
        />
      ) : null}
    </section>
  );
}

import type { AnchorMatch, Perspective } from "@/lib/types";
import AnchorTrigger from "@/components/AnchorTrigger";

const UNSUPPORTED_HINT = "有一点在你的描述中没有直接的事实依据";
const LOW_CONFIDENCE_HINT = "展开低置信度推演";

interface PerspectiveCardProps {
  perspective: Perspective;
  selected: boolean;
  anchor?: AnchorMatch;
  onSelect: (id: string) => void;
  onOpenAnchor?: (match: AnchorMatch) => void;
}

function PerspectiveBody({ perspective }: { perspective: Perspective }) {
  return (
    <div
      className="perspective-text"
      data-testid={`perspective-body-${perspective.id}`}
    >
      {perspective.text}
    </div>
  );
}

export default function PerspectiveCard({
  perspective,
  selected,
  anchor,
  onSelect,
  onOpenAnchor,
}: PerspectiveCardProps) {
  const body = <PerspectiveBody perspective={perspective} />;

  let content = body;
  if (perspective.unsupported) {
    content = (
      <details className="fold">
        <summary>{UNSUPPORTED_HINT}</summary>
        {perspective.confidence === "low" ? (
          <details className="fold fold-inner">
            <summary>{LOW_CONFIDENCE_HINT}</summary>
            {body}
          </details>
        ) : (
          body
        )}
      </details>
    );
  } else if (perspective.confidence === "low") {
    content = (
      <details className="fold">
        <summary>{LOW_CONFIDENCE_HINT}</summary>
        {body}
      </details>
    );
  }

  const evidenceLabel =
    perspective.evidence_ids.length > 0
      ? `证据 ${perspective.evidence_ids.join("、")}`
      : "无直接证据";

  return (
    <article
      className={selected ? "perspective-card is-selected" : "perspective-card"}
      data-testid={`perspective-${perspective.id}`}
      tabIndex={0}
      onClick={() => onSelect(perspective.id)}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onSelect(perspective.id);
        }
      }}
    >
      <div className="perspective-meta">
        <span className={`confidence confidence-${perspective.confidence}`}>
          置信度 {perspective.confidence}
        </span>
        <span className="evidence-label">{evidenceLabel}</span>
      </div>

      {content}

      <p className="boundary-notice">{perspective.boundary_notice}</p>

      {anchor && onOpenAnchor ? (
        <AnchorTrigger match={anchor} onOpen={onOpenAnchor} />
      ) : null}
    </article>
  );
}

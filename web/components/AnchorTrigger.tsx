import type { AnchorMatch } from "@/lib/types";

interface AnchorTriggerProps {
  match: AnchorMatch;
  onOpen: (match: AnchorMatch) => void;
}

export default function AnchorTrigger({ match, onOpen }: AnchorTriggerProps) {
  return (
    <button
      type="button"
      className="anchor-trigger"
      data-testid={`anchor-trigger-${match.perspective_id}`}
      onClick={(event) => {
        event.stopPropagation();
        onOpen(match);
      }}
    >
      有人走过类似的路
    </button>
  );
}

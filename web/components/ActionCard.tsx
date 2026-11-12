import type { ActionUnit } from "@/lib/types";

export default function ActionCard({ action }: { action: ActionUnit }) {
  const isRedirect = action.type === "boundary_redirect";

  return (
    <section className="action-card" data-testid="action-card">
      <p className="eyebrow">一个可以在现实中执行的动作</p>
      <p className="action-text">{action.text}</p>
      {!isRedirect && action.evidence_ids.length > 0 ? (
        <p className="evidence-label">证据 {action.evidence_ids.join("、")}</p>
      ) : null}
    </section>
  );
}

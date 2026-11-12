import type { Fact } from "@/lib/types";

interface FactListProps {
  facts: Fact[];
  highlightedIds: Set<string>;
}

export default function FactList({ facts, highlightedIds }: FactListProps) {
  return (
    <ul className="fact-list" data-testid="facts-list">
      {facts.map((fact) => {
        const highlighted = highlightedIds.has(fact.id);
        return (
          <li
            key={fact.id}
            data-testid={`fact-row-${fact.id}`}
            data-highlighted={highlighted ? "true" : "false"}
            className={highlighted ? "fact-row is-highlighted" : "fact-row"}
          >
            <span className="fact-id">{fact.id}</span>
            <span>{fact.fact}</span>
          </li>
        );
      })}
    </ul>
  );
}

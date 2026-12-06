"use client";

import { motion, useReducedMotion } from "framer-motion";
import {
  useLayoutEffect,
  useState,
  type RefObject,
} from "react";

interface EvidenceConnectionProps {
  perspectiveId: string | null;
  evidenceIds: readonly string[];
  containerRef: RefObject<HTMLDivElement | null>;
}

interface ConnectionPath {
  id: string;
  d: string;
}

export default function EvidenceConnection({
  perspectiveId,
  evidenceIds,
  containerRef,
}: EvidenceConnectionProps) {
  const [paths, setPaths] = useState<ConnectionPath[]>([]);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const reduceMotion = useReducedMotion();

  useLayoutEffect(() => {
    const container = containerRef.current;
    if (!container) {
      return;
    }

    const redraw = (): void => {
      if (!perspectiveId || evidenceIds.length === 0) {
        setPaths([]);
        setSize({ width: 0, height: 0 });
        return;
      }

      const perspective = container.querySelector<HTMLElement>(
        `[data-testid="perspective-${perspectiveId}"]`,
      );
      if (!perspective) {
        setPaths([]);
        setSize({ width: 0, height: 0 });
        return;
      }

      const containerRect = container.getBoundingClientRect();
      const perspectiveRect = perspective.getBoundingClientRect();
      const start = {
        x: perspectiveRect.left - containerRect.left,
        y: perspectiveRect.top + perspectiveRect.height / 2 - containerRect.top,
      };

      const nextPaths: ConnectionPath[] = [];
      for (const evidenceId of evidenceIds) {
        const fact = container.querySelector<HTMLElement>(
          `[data-testid="fact-row-${evidenceId}"]`,
        );
        if (!fact) {
          continue;
        }
        const factRect = fact.getBoundingClientRect();
        const end = {
          x: factRect.right - containerRect.left,
          y: factRect.top + factRect.height / 2 - containerRect.top,
        };
        const offset = Math.max(24, Math.abs(end.x - start.x) * 0.45);
        nextPaths.push({
          id: `${perspectiveId}-${evidenceId}`,
          d: `M ${start.x} ${start.y} C ${start.x + offset} ${start.y}, ${end.x - offset} ${end.y}, ${end.x} ${end.y}`,
        });
      }

      setSize({
        width: Math.max(1, containerRect.width),
        height: Math.max(1, containerRect.height),
      });
      setPaths(nextPaths);
    };

    redraw();
    const observer = new ResizeObserver(redraw);
    observer.observe(container);
    window.addEventListener("resize", redraw);

    return () => {
      observer.disconnect();
      window.removeEventListener("resize", redraw);
    };
  }, [containerRef, evidenceIds, perspectiveId]);

  if (paths.length === 0) {
    return null;
  }

  return (
    <svg
      className="evidence-connection"
      data-testid="evidence-connection"
      aria-hidden="true"
      viewBox={`0 0 ${size.width} ${size.height}`}
    >
      {paths.map((path) => (
        <motion.path
          key={path.id}
          d={path.d}
          initial={{ pathLength: reduceMotion ? 1 : 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: reduceMotion ? 0 : 0.35, ease: "easeOut" }}
        />
      ))}
    </svg>
  );
}

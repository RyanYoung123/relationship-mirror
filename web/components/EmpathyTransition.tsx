"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";

const EASE = [0.22, 0.61, 0.36, 1] as const;

const LINE_1_FADE_IN_MS = 800;
const LINE_1_EXIT_AT_MS = 800;
const LINE_2_ENTER_AT_MS = 1000;
const COMPLETE_AT_MS = 1800;

export const EMPATHY_LINE_1 = "我看到了你的委屈。";
export const EMPATHY_LINE_2 =
  "现在，让我们看看，除了你的推测，那些可观察的事实是什么。";

interface EmpathyTransitionProps {
  onComplete?: () => void;
}

export default function EmpathyTransition({
  onComplete,
}: EmpathyTransitionProps) {
  const [showFirst, setShowFirst] = useState(true);
  const [showSecond, setShowSecond] = useState(false);
  const onCompleteRef = useRef(onComplete);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    onCompleteRef.current = onComplete;
  }, [onComplete]);

  useEffect(() => {
    const exitFirst = window.setTimeout(
      () => setShowFirst(false),
      LINE_1_EXIT_AT_MS,
    );
    const enterSecond = window.setTimeout(
      () => setShowSecond(true),
      LINE_2_ENTER_AT_MS,
    );
    const complete = window.setTimeout(
      () => onCompleteRef.current?.(),
      COMPLETE_AT_MS,
    );

    return () => {
      window.clearTimeout(exitFirst);
      window.clearTimeout(enterSecond);
      window.clearTimeout(complete);
    };
  }, []);

  const fadeInSeconds = reduceMotion ? 0 : LINE_1_FADE_IN_MS / 1000;
  const fadeOutSeconds = reduceMotion ? 0 : 0.2;

  return (
    <div
      className="empathy-overlay"
      data-testid="empathy-transition"
      role="status"
      aria-live="polite"
      aria-atomic="true"
    >
      <div className="empathy-stage">
        <AnimatePresence>
          {showFirst ? (
            <motion.p
              key="empathy-line-1"
              className="empathy-line"
              data-testid="empathy-line-1"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{
                opacity: 0,
                transition: { duration: fadeOutSeconds, ease: EASE },
              }}
              transition={{ duration: fadeInSeconds, ease: EASE }}
            >
              {EMPATHY_LINE_1}
            </motion.p>
          ) : null}
        </AnimatePresence>

        <AnimatePresence>
          {showSecond ? (
            <motion.p
              key="empathy-line-2"
              className="empathy-line"
              data-testid="empathy-line-2"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: fadeInSeconds, ease: EASE }}
            >
              {EMPATHY_LINE_2}
            </motion.p>
          ) : null}
        </AnimatePresence>
      </div>
    </div>
  );
}

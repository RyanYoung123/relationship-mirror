"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";

const EASE = [0.22, 0.61, 0.36, 1] as const;

export const EMPATHY_MIN_VISIBLE_MS = 4500;
const LINE_1_EXIT_AT_MS = 1500;
const LINE_2_ENTER_AT_MS = 1500;
const LINE_2_EXIT_AT_MS = 3500;
const LINE_3_ENTER_AT_MS = 3500;
const FADE_MS = 400;

export const EMPATHY_LINE_1 = "我看到了你的委屈。";
export const EMPATHY_LINE_2 =
  "现在，让我们看看，除了你的推测，那些可观察的事实是什么。";
export const EMPATHY_LINE_3 = "正在整理事实与推演";

export default function EmpathyTransition() {
  const [showFirst, setShowFirst] = useState(true);
  const [showSecond, setShowSecond] = useState(false);
  const [showThird, setShowThird] = useState(false);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    const exitFirst = window.setTimeout(
      () => setShowFirst(false),
      LINE_1_EXIT_AT_MS,
    );
    const enterSecond = window.setTimeout(
      () => setShowSecond(true),
      LINE_2_ENTER_AT_MS,
    );
    const exitSecond = window.setTimeout(
      () => setShowSecond(false),
      LINE_2_EXIT_AT_MS,
    );
    const enterThird = window.setTimeout(
      () => setShowThird(true),
      LINE_3_ENTER_AT_MS,
    );

    return () => {
      window.clearTimeout(exitFirst);
      window.clearTimeout(enterSecond);
      window.clearTimeout(exitSecond);
      window.clearTimeout(enterThird);
    };
  }, []);

  const fadeInSeconds = reduceMotion ? 0 : FADE_MS / 1000;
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
              exit={{
                opacity: 0,
                transition: { duration: fadeOutSeconds, ease: EASE },
              }}
              transition={{ duration: fadeInSeconds, ease: EASE }}
            >
              {EMPATHY_LINE_2}
            </motion.p>
          ) : null}
        </AnimatePresence>

        <AnimatePresence>
          {showThird ? (
            <motion.p
              key="empathy-line-3"
              className="empathy-line"
              data-testid="empathy-line-3"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: fadeInSeconds, ease: EASE }}
            >
              {EMPATHY_LINE_3}
              <span className="empathy-dots" aria-hidden="true">
                ...
              </span>
            </motion.p>
          ) : null}
        </AnimatePresence>
      </div>
    </div>
  );
}

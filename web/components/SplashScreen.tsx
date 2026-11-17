"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";

const SPLASH_KEY = "mirror:splash-seen";
const EASE = [0.22, 0.61, 0.36, 1] as const;

let splashInitialized = false;
let splashDecision = false;

function shouldShowSplash(): boolean {
  if (splashInitialized) {
    return splashDecision;
  }
  splashInitialized = true;
  try {
    if (window.sessionStorage.getItem(SPLASH_KEY)) {
      splashDecision = false;
      return false;
    }
    window.sessionStorage.setItem(SPLASH_KEY, "1");
  } catch {
    // Private mode / storage disabled: still show the splash once.
  }
  splashDecision = true;
  return true;
}

export default function SplashScreen() {
  const [visible, setVisible] = useState<boolean | null>(null);
  const [leaving, setLeaving] = useState(false);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    setVisible(shouldShowSplash());
  }, []);

  useEffect(() => {
    if (!visible) {
      return;
    }
    const fadeOut = window.setTimeout(() => setLeaving(true), 2000);
    const remove = window.setTimeout(() => setVisible(false), 2400);
    return () => {
      window.clearTimeout(fadeOut);
      window.clearTimeout(remove);
    };
  }, [visible]);

  if (!visible) {
    return null;
  }

  return (
    <motion.div
      className="splash-screen"
      data-testid="splash-screen"
      style={{ pointerEvents: leaving ? "none" : "auto" }}
      initial={{ opacity: 1 }}
      animate={{ opacity: leaving ? 0 : 1 }}
      transition={{ duration: reduceMotion ? 0 : 0.4, ease: EASE }}
    >
      <div className="splash-content">
        <motion.div
          className="splash-logo"
          data-testid="splash-logo"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: reduceMotion ? 0 : 0.5, ease: EASE }}
        >
          <span className="splash-mark" aria-hidden="true">
            照
          </span>
          <span>照见 MIRROR</span>
        </motion.div>

        <motion.p
          className="splash-copy"
          data-testid="splash-copy"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{
            duration: reduceMotion ? 0 : 0.7,
            delay: 0.8,
            ease: EASE,
          }}
        >
          人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。
        </motion.p>
      </div>
    </motion.div>
  );
}

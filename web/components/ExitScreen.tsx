"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { pickEasterEgg, pickFarewell } from "@/lib/farewells";
import type { ToneType } from "@/lib/tone";

const EASE = [0.22, 0.61, 0.36, 1] as const;

interface ExitScreenProps {
  toneType: ToneType;
  onClose: () => void;
}

export default function ExitScreen({ toneType, onClose }: ExitScreenProps) {
  const [farewell] = useState(() => pickFarewell(toneType));
  const [tip, setTip] = useState<string | null>(null);
  const [closing, setClosing] = useState(false);
  const closedRef = useRef(false);
  const onCloseRef = useRef(onClose);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  function finishClose(): void {
    if (closedRef.current) {
      return;
    }
    closedRef.current = true;
    onCloseRef.current();
  }

  useEffect(() => {
    if (!closing) {
      return;
    }
    const timer = window.setTimeout(
      finishClose,
      reduceMotion ? 0 : 420,
    );
    return () => window.clearTimeout(timer);
  }, [closing, reduceMotion]);

  return (
    <section
      className="exit-screen"
      data-testid="exit-screen"
      aria-live="polite"
    >
      <div className="exit-content">
        <motion.p
          className="exit-farewell"
          data-testid="exit-farewell"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: reduceMotion ? 0 : 1.2, ease: EASE }}
        >
          {farewell}
        </motion.p>

        {tip ? (
          <motion.p
            className="exit-tip"
            data-testid="exit-tip"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: reduceMotion ? 0 : 0.4, ease: EASE }}
          >
            {tip}
          </motion.p>
        ) : null}

        <button
          type="button"
          className="primary exit-close"
          data-testid="exit-close"
          disabled={closing}
          onClick={() => setClosing(true)}
        >
          我已准备好，去面对现实
        </button>

        {tip === null ? (
          <button
            type="button"
            className="exit-easter-egg"
            data-testid="exit-easter-egg"
            disabled={closing}
            onClick={() => setTip(pickEasterEgg())}
          >
            如果你觉得现在有些沉重，可以点这里
          </button>
        ) : null}
      </div>

      {closing ? (
        <motion.div
          className="exit-whiteout"
          data-testid="exit-whiteout"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{
            duration: reduceMotion ? 0 : 0.4,
            ease: EASE,
          }}
          onAnimationComplete={finishClose}
        />
      ) : null}
    </section>
  );
}

"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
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
  const reduceMotion = useReducedMotion();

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
          onClick={onClose}
        >
          我已准备好，去面对现实
        </button>

        {tip === null ? (
          <button
            type="button"
            className="exit-easter-egg"
            data-testid="exit-easter-egg"
            onClick={() => setTip(pickEasterEgg())}
          >
            如果你觉得现在有些沉重，可以点这里
          </button>
        ) : null}
      </div>
    </section>
  );
}

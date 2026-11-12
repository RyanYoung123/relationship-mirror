"use client";

import { useState } from "react";
import type { StopLossResponse } from "@/lib/types";

interface StopLossNoticeProps {
  data: StopLossResponse;
  onLetGo: () => void;
}

export default function StopLossNotice({
  data,
  onLetGo,
}: StopLossNoticeProps) {
  const [showAction, setShowAction] = useState(false);

  return (
    <section className="stop-loss" data-testid="stop-loss-view">
      <p className="eyebrow">先停一下</p>
      <h1>分析已经够了</h1>
      <p className="stop-loss-message">{data.message}</p>

      {showAction ? (
        <p className="previous-action" data-testid="previous-action">
          {data.previous_action}
        </p>
      ) : null}

      <div className="result-actions">
        <button
          type="button"
          className="primary"
          onClick={() => setShowAction(true)}
        >
          把这个问题问出来（回顾行动卡）
        </button>
        <button type="button" className="secondary" onClick={onLetGo}>
          暂时放下
        </button>
      </div>
    </section>
  );
}

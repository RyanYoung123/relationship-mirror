"use client";

import { useState } from "react";
import PrivacyNotice from "@/components/PrivacyNotice";
import type { IntakeValidateRequest } from "@/lib/types";

interface IntakeFormProps {
  notice?: string;
  busy?: boolean;
  onSubmit: (input: IntakeValidateRequest) => void;
}

const FIELD_LIMIT = 2000;
const LENGTH_HINT_THRESHOLD = 1500;

function FieldFeedback({ id, value }: { id: string; value: string }) {
  return (
    <div className="field-feedback">
      {value.length >= LENGTH_HINT_THRESHOLD ? (
        <span className="field-length-hint" data-testid={`${id}-length-hint`}>
          请尽量简短
        </span>
      ) : null}
      <span className="field-count" data-testid={`${id}-count`}>
        {value.length}/{FIELD_LIMIT}
      </span>
    </div>
  );
}

export default function IntakeForm({
  notice,
  busy = false,
  onSubmit,
}: IntakeFormProps) {
  const [facts, setFacts] = useState("");
  const [thoughts, setThoughts] = useState("");

  return (
    <>
      <p className="hero-reception" data-testid="hero-reception">
        人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。
      </p>
      <p className="field-hint" data-testid="relationship-hint">
        写清关系（如男朋友、同事、父母）、时间、具体行为和对方反应，会更容易匹配到相似经历。
      </p>

      <form
        className="intake"
        data-testid="intake-form"
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit({ facts, thoughts });
        }}
      >
      <div className="field field-facts">
        <label htmlFor="facts-field">
          <span className="field-symbol" data-testid="facts-marker" aria-hidden="true" />
          发生了什么
          <span className="field-hint">
            只写可被第三方观察到的行为、语言、时间和场景
          </span>
        </label>
        <div className="field-control">
          <textarea
            id="facts-field"
            data-testid="facts-field"
            value={facts}
            maxLength={FIELD_LIMIT}
            rows={7}
            placeholder="只写你看到的、听到的。比如：对方3小时没回消息。"
            onChange={(event) => setFacts(event.target.value)}
          />
          <FieldFeedback id="facts" value={facts} />
        </div>
      </div>

      <div className="field field-thoughts">
        <label htmlFor="thoughts-field">
          <span className="field-symbol" data-testid="thoughts-marker" aria-hidden="true" />
          我当时怎么想的
          <span className="field-hint">你的解读、情绪与推断</span>
        </label>
        <div className="field-control">
          <textarea
            id="thoughts-field"
            data-testid="thoughts-field"
            value={thoughts}
            maxLength={FIELD_LIMIT}
            rows={5}
            placeholder="写下你当时的感受和猜测。比如：我觉得他不在乎我。"
            onChange={(event) => setThoughts(event.target.value)}
          />
          <FieldFeedback id="thoughts" value={thoughts} />
        </div>
      </div>

      <button
        className="primary"
        data-testid="submit-button"
        type="submit"
        disabled={busy}
      >
        开始分析
      </button>

      {notice ? (
        <p className="notice" data-testid="intake-notice" role="alert">
          {notice}
        </p>
      ) : null}
      </form>
      <PrivacyNotice />
    </>
  );
}

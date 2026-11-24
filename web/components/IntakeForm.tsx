"use client";

import { useState } from "react";
import type { IntakeValidateRequest } from "@/lib/types";

interface IntakeFormProps {
  notice?: string;
  busy?: boolean;
  onSubmit: (input: IntakeValidateRequest) => void;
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
      <div className="field">
        <label htmlFor="facts-field">
          发生了什么
          <span className="field-hint">
            只写可被第三方观察到的行为、语言、时间和场景
          </span>
        </label>
        <textarea
          id="facts-field"
          data-testid="facts-field"
          value={facts}
          maxLength={2000}
          rows={7}
          placeholder="例如：我发了三条消息，对方 6 小时没有回复。"
          onChange={(event) => setFacts(event.target.value)}
        />
      </div>

      <div className="field">
        <label htmlFor="thoughts-field">
          我当时怎么想的
          <span className="field-hint">你的解读、情绪与推断</span>
        </label>
        <textarea
          id="thoughts-field"
          data-testid="thoughts-field"
          value={thoughts}
          maxLength={2000}
          rows={5}
          placeholder="例如：我觉得他不在乎我。"
          onChange={(event) => setThoughts(event.target.value)}
        />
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
    </>
  );
}

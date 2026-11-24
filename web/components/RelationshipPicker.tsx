"use client";

import { useState } from "react";
import type {
  RelationshipContextInput,
  RelationshipInputType,
  RelationshipType,
} from "@/lib/types";

const OPTIONS: Array<{
  key: string;
  label: string;
  type: RelationshipInputType;
  subject: string | null;
}> = [
  { key: "boyfriend", label: "男朋友", type: "romantic", subject: "男朋友" },
  { key: "girlfriend", label: "女朋友", type: "romantic", subject: "女朋友" },
  { key: "partner", label: "伴侣", type: "romantic", subject: "伴侣" },
  { key: "spouse", label: "配偶", type: "romantic", subject: "配偶" },
  { key: "parents", label: "父母", type: "family", subject: "父母" },
  { key: "children", label: "子女", type: "family", subject: "子女" },
  { key: "colleague", label: "同事", type: "work", subject: "同事" },
  { key: "leader", label: "领导", type: "work", subject: "领导" },
  { key: "friend", label: "朋友", type: "friend", subject: "朋友" },
  { key: "other", label: "其他", type: "other", subject: null },
  { key: "unknown", label: "不确定", type: "unknown", subject: null },
];

const OTHER_MAP: Array<[string, RelationshipType]> = [
  ["前男友", "romantic"],
  ["前女友", "romantic"],
  ["前任", "romantic"],
  ["婆婆", "family"],
  ["岳父", "family"],
  ["岳母", "family"],
  ["公公", "family"],
  ["亲戚", "family"],
  ["客户", "work"],
  ["领导", "work"],
  ["同事", "work"],
  ["同学", "friend"],
  ["朋友", "friend"],
  ["房东", "stranger"],
  ["邻居", "stranger"],
  ["陌生人", "stranger"],
];

function mapOther(label: string): RelationshipType {
  const text = label.trim();
  for (const [term, type] of OTHER_MAP) {
    if (text.includes(term)) {
      return type;
    }
  }
  return "unknown";
}

interface RelationshipPickerProps {
  message?: string;
  submitLabel?: string;
  busy?: boolean;
  onSubmit: (context: RelationshipContextInput) => void;
  onCancel?: () => void;
}

export default function RelationshipPicker({
  message = "请补充你和对方的关系，这样我才能更精准地匹配相似经历。",
  submitLabel = "开始分析",
  busy = false,
  onSubmit,
  onCancel,
}: RelationshipPickerProps) {
  const [selected, setSelected] = useState("");
  const [otherLabel, setOtherLabel] = useState("");
  const [otherCategory, setOtherCategory] =
    useState<RelationshipType>("unknown");

  const isOther = selected === "other";

  function selectOption(key: string): void {
    setSelected(key);
    if (key !== "other") {
      setOtherLabel("");
      setOtherCategory("unknown");
    }
  }

  function updateOtherLabel(value: string): void {
    setOtherLabel(value);
    setOtherCategory(mapOther(value));
  }

  function handleSubmit(): void {
    if (!selected || busy) {
      return;
    }

    const option = OPTIONS.find((item) => item.key === selected);
    if (!option) {
      return;
    }

    if (selected === "other") {
      const label = otherLabel.trim();
      if (!label) {
        return;
      }
      onSubmit({
        relationship_type: otherCategory,
        relationship_subject: label,
      });
      return;
    }

    onSubmit({
      relationship_type: option.type,
      relationship_subject: option.subject,
    });
  }

  return (
    <section className="relationship-picker" data-testid="relationship-picker">
      <p className="relationship-picker-message">{message}</p>

      <div className="relationship-options">
        {OPTIONS.map((option) => (
          <button
            type="button"
            key={option.key}
            className={
              selected === option.key
                ? "relationship-option is-selected"
                : "relationship-option"
            }
            data-testid={`relationship-option-${option.key}`}
            onClick={() => selectOption(option.key)}
            disabled={busy}
          >
            {option.label}
          </button>
        ))}
      </div>

      {isOther ? (
        <div className="relationship-other">
          <label className="field">
            <span>具体关系</span>
            <input
              type="text"
              data-testid="relationship-other-input"
              value={otherLabel}
              maxLength={20}
              placeholder="例如：前男友、婆婆、房东"
              onChange={(event) => updateOtherLabel(event.target.value)}
              disabled={busy}
            />
          </label>

          <label className="field">
            <span>更接近哪一类</span>
            <select
              data-testid="relationship-other-category"
              value={otherCategory}
              onChange={(event) =>
                setOtherCategory(event.target.value as RelationshipType)
              }
              disabled={busy}
            >
              <option value="unknown">不确定</option>
              <option value="romantic">伴侣</option>
              <option value="family">家人</option>
              <option value="work">职场</option>
              <option value="friend">朋友</option>
              <option value="stranger">陌生人</option>
            </select>
          </label>
        </div>
      ) : null}

      <div className="relationship-actions">
        <button
          type="button"
          className="primary"
          data-testid="relationship-submit"
          onClick={handleSubmit}
          disabled={busy || !selected || (isOther && !otherLabel.trim())}
        >
          {submitLabel}
        </button>

        {onCancel ? (
          <button
            type="button"
            className="secondary"
            data-testid="relationship-cancel"
            onClick={onCancel}
            disabled={busy}
          >
            返回修改
          </button>
        ) : null}
      </div>
    </section>
  );
}

"use client";

import { useEffect, useRef, useState } from "react";

export default function PrivacyNotice() {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) {
      return;
    }

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();

    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        setOpen(false);
      }
    }

    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
      triggerRef.current?.focus();
    };
  }, [open]);

  return (
    <div className="privacy-entry">
      <button
        type="button"
        className="privacy-trigger"
        data-testid="privacy-open"
        ref={triggerRef}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen(true)}
      >
        数据与隐私说明
      </button>

      {open ? (
        <div
          className="privacy-backdrop"
          data-testid="privacy-backdrop"
          onClick={(event) => {
            if (event.target === event.currentTarget) {
              setOpen(false);
            }
          }}
        >
          <section
            className="privacy-dialog"
            data-testid="privacy-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="privacy-title"
          >
            <p className="eyebrow">数据与隐私</p>
            <h2 id="privacy-title">数据与隐私说明</h2>

            <ol className="privacy-list" data-testid="privacy-list">
              <li>
                <strong>不保存输入：</strong>您的倾诉仅用于本次分析，从不存储。
              </li>
              <li>
                <strong>刷新即焚：</strong>分析结果仅在当前会话有效，关闭即销毁。
              </li>
              <li>
                <strong>索引与跳转：</strong>答主经历来自知乎索引，点击将跳转至知乎原帖阅读。
              </li>
            </ol>

            <div className="privacy-actions">
              <button
                type="button"
                className="primary"
                data-testid="privacy-close"
                ref={closeRef}
                onClick={() => setOpen(false)}
              >
                我知道了
              </button>
            </div>
          </section>
        </div>
      ) : null}
    </div>
  );
}

"use client";

import { useEffect, useRef, useState } from "react";
import AnalysisResult from "@/components/AnalysisResult";
import EmpathyTransition from "@/components/EmpathyTransition";
import ErrorNotice from "@/components/ErrorNotice";
import ExitScreen from "@/components/ExitScreen";
import IntakeForm from "@/components/IntakeForm";
import RelationshipPicker from "@/components/RelationshipPicker";
import ResultActions from "@/components/ResultActions";
import SafetyNotice from "@/components/SafetyNotice";
import StopLossNotice from "@/components/StopLossNotice";
import { ApiError, analyze, rematchAnchors, validateIntake } from "@/lib/api";
import { clearResult, clearSplashSeen, loadResult, saveResult } from "@/lib/storage";
import { inferToneType, type ToneType } from "@/lib/tone";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  CrisisResponse,
  IntakeValidateRequest,
  OkResponse,
  StopLossResponse,
} from "@/lib/types";

const EMPATHY_MIN_VISIBLE_MS = 1800;
const EMPATHY_WAITING_AT_MS = 2000;

function delay(milliseconds: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, milliseconds);
  });
}

type View =
  | { kind: "intake"; notice?: string }
  | { kind: "confirming"; startedAt: number }
  | { kind: "waiting" }
  | { kind: "result"; data: OkResponse }
  | { kind: "relationship"; input: IntakeValidateRequest; message: string }
  | { kind: "safety"; data: CrisisResponse }
  | { kind: "stop_loss"; data: StopLossResponse }
  | { kind: "exit"; toneType: ToneType }
  | { kind: "error"; message: string; retryable: boolean; input: AnalyzeRequest };

export default function HomePage() {
  const [view, setView] = useState<View>({ kind: "intake" });
  const waitingTimerRef = useRef<number | null>(null);

  function clearWaitingTimer(): void {
    if (waitingTimerRef.current !== null) {
      window.clearTimeout(waitingTimerRef.current);
      waitingTimerRef.current = null;
    }
  }

  useEffect(() => {
    const saved = loadResult();
    if (saved) {
      setView({ kind: "result", data: saved });
    }
  }, []);

  useEffect(() => {
    return () => {
      clearWaitingTimer();
    };
  }, []);

  function applyResponse(data: AnalyzeResponse): void {
    clearWaitingTimer();
    if (data.status === "ok") {
      saveResult(data);
      setView({ kind: "result", data });
      return;
    }
    if (data.status === "stop_loss") {
      setView({ kind: "stop_loss", data });
      return;
    }
    if (data.status === "crisis") {
      setView({ kind: "safety", data });
      return;
    }
    setView({ kind: "intake", notice: data.message });
  }

  function applyError(error: unknown, input: AnalyzeRequest): void {
    clearWaitingTimer();
    if (error instanceof ApiError) {
      setView({
        kind: "error",
        message: error.message,
        retryable: error.retryable,
        input,
      });
      return;
    }
    setView({
      kind: "error",
      message: "请求失败，请稍后重试。",
      retryable: true,
      input,
    });
  }

  async function runAnalysis(input: AnalyzeRequest): Promise<void> {
    const startedAt = Date.now();
    clearWaitingTimer();
    setView({ kind: "confirming", startedAt });
    waitingTimerRef.current = window.setTimeout(() => {
      setView((current) =>
        current.kind === "confirming" ? { kind: "waiting" } : current,
      );
      waitingTimerRef.current = null;
    }, EMPATHY_WAITING_AT_MS);

    try {
      const data = await analyze(input);
      if (data.status === "needs_relationship") {
        clearWaitingTimer();
        setView({
          kind: "relationship",
          input: { facts: input.facts, thoughts: input.thoughts },
          message: data.message,
        });
        return;
      }
      if (
        data.status === "stop_loss" ||
        data.status === "crisis" ||
        data.status === "needs_revision" ||
        data.status === "empty_facts"
      ) {
        applyResponse(data);
        return;
      }

      const remaining = EMPATHY_MIN_VISIBLE_MS - (Date.now() - startedAt);
      if (remaining > 0) {
        await delay(remaining);
      }
      applyResponse(data);
    } catch (error) {
      applyError(error, input);
    }
  }

  async function handleSubmit(input: IntakeValidateRequest): Promise<void> {
    try {
      const preflight = await validateIntake(input);
      if (preflight.status === "needs_revision" || preflight.status === "empty_facts") {
        setView({ kind: "intake", notice: preflight.message });
        return;
      }
      if (preflight.status === "crisis") {
        setView({ kind: "safety", data: preflight });
        return;
      }
      if (preflight.status === "needs_relationship") {
        setView({
          kind: "relationship",
          input,
          message: preflight.message,
        });
        return;
      }
      await runAnalysis({ ...input });
    } catch (error) {
      applyError(error, { facts: input.facts, thoughts: input.thoughts });
    }
  }

  return (
    <main>
      <header className="page-header">
        <p className="eyebrow">照见 Mirror</p>
        <h1>把「发生了什么」和「我怎么想」分开</h1>
        <p className="lede">
          先固定可观察的事实，再看基于事实的多种推演，最后只带走一个能在现实中执行的动作。
        </p>
      </header>

      {view.kind === "intake" ? (
        <IntakeForm
          notice={view.notice}
          busy={false}
          onSubmit={(input) => {
            void handleSubmit(input);
          }}
        />
      ) : null}

      {view.kind === "relationship" ? (
        <RelationshipPicker
          message={view.message}
          submitLabel="开始分析"
          onSubmit={(context) => {
            void runAnalysis({
              facts: view.input.facts,
              thoughts: view.input.thoughts,
              ...context,
            });
          }}
          onCancel={() => setView({ kind: "intake" })}
        />
      ) : null}

      {view.kind === "confirming" ? <EmpathyTransition /> : null}

      {view.kind === "waiting" ? (
        <div
          className="empathy-overlay"
          data-testid="waiting-state"
          role="status"
          aria-live="polite"
        >
          <div className="empathy-stage">
            <p className="empathy-line">正在整理事实与推演…</p>
          </div>
        </div>
      ) : null}

      {view.kind === "result" ? (
        <>
          <AnalysisResult
            data={view.data}
            onRematch={async (context) => {
              const updated = await rematchAnchors({
                analysis_id: view.data.analysis_id,
                facts: view.data.facts,
                perspectives: view.data.perspectives,
                ...context,
              });
              const merged: OkResponse = {
                ...view.data,
                anchor_status: updated.anchor_status,
                used_keyword: updated.used_keyword,
                anchor_keywords: updated.anchor_keywords,
                anchor_indexes: updated.anchor_indexes,
              };
              saveResult(merged);
              setView({ kind: "result", data: merged });
            }}
          />
          <ResultActions
            onReread={() => {
              document
                .querySelector<HTMLElement>('[data-testid="result-heading"]')
                ?.focus();
            }}
            onSupplement={() => {
              clearResult();
              setView({ kind: "intake" });
            }}
            onReturn={() => {
              setView({
                kind: "exit",
                toneType: inferToneType(view.data),
              });
            }}
          />
        </>
      ) : null}

      {view.kind === "exit" ? (
        <ExitScreen
          toneType={view.toneType}
          onClose={() => {
            clearResult();
            clearSplashSeen();
            setView({ kind: "intake" });
          }}
        />
      ) : null}

      {view.kind === "safety" ? <SafetyNotice data={view.data} /> : null}

      {view.kind === "stop_loss" ? (
        <StopLossNotice
          data={view.data}
          onLetGo={() => {
            clearResult();
            setView({ kind: "intake" });
          }}
        />
      ) : null}

      {view.kind === "error" ? (
        <ErrorNotice
          message={view.message}
          retryable={view.retryable}
          onRetry={() => {
            void runAnalysis(view.input);
          }}
          onBack={() => {
            setView({ kind: "intake" });
          }}
        />
      ) : null}
    </main>
  );
}

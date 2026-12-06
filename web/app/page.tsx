"use client";

import { useEffect, useState } from "react";
import AnalysisResult from "@/components/AnalysisResult";
import EmpathyTransition, {
  EMPATHY_MIN_VISIBLE_MS,
} from "@/components/EmpathyTransition";
import ErrorNotice from "@/components/ErrorNotice";
import ExitScreen from "@/components/ExitScreen";
import IntakeForm from "@/components/IntakeForm";
import RelationshipPicker from "@/components/RelationshipPicker";
import ResetControl from "@/components/ResetControl";
import ResultActions from "@/components/ResultActions";
import SafetyNotice from "@/components/SafetyNotice";
import StopLossNotice from "@/components/StopLossNotice";
import { ApiError, analyze, rematchAnchors, validateIntake } from "@/lib/api";
import { clearResult, clearSplashSeen, saveResult } from "@/lib/storage";
import { inferToneType, type ToneType } from "@/lib/tone";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  CrisisResponse,
  IntakeValidateRequest,
  OkResponse,
  StopLossResponse,
} from "@/lib/types";

function delay(milliseconds: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, milliseconds);
  });
}

type View =
  | { kind: "intake"; notice?: string }
  | { kind: "confirming" }
  | { kind: "result"; data: OkResponse }
  | { kind: "relationship"; input: IntakeValidateRequest; message: string }
  | { kind: "safety"; data: CrisisResponse }
  | { kind: "stop_loss"; data: StopLossResponse }
  | { kind: "exit"; toneType: ToneType }
  | { kind: "error"; message: string; retryable: boolean; input: AnalyzeRequest };

export default function HomePage() {
  const [view, setView] = useState<View>({ kind: "intake" });
  const [intakeKey, setIntakeKey] = useState(0);

  useEffect(() => {
    clearResult();
  }, []);

  function handleReset(): void {
    clearResult();
    setIntakeKey((key) => key + 1);
    setView({ kind: "intake" });
  }

  function applyResponse(data: AnalyzeResponse): void {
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
    setView({ kind: "confirming" });

    const outcome = await analyze(input)
      .then((data) => ({ data }))
      .catch((error: unknown) => ({ error }));

    const remaining = EMPATHY_MIN_VISIBLE_MS - (Date.now() - startedAt);
    if (remaining > 0) {
      await delay(remaining);
    }

    if ("error" in outcome) {
      applyError(outcome.error, input);
      return;
    }

    const data = outcome.data;
    if (data.status === "needs_relationship") {
      setView({
        kind: "relationship",
        input: { facts: input.facts, thoughts: input.thoughts },
        message: data.message,
      });
      return;
    }
    applyResponse(data);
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
        <>
          <ResetControl onReset={handleReset} />
          <IntakeForm
            key={intakeKey}
            notice={view.notice}
            busy={false}
            onSubmit={(input) => {
              void handleSubmit(input);
            }}
          />
        </>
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

      {view.kind === "result" ? (
        <>
          <ResetControl onReset={handleReset} />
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

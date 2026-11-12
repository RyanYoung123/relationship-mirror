"use client";

import { useEffect, useState } from "react";
import IntakeForm from "@/components/IntakeForm";
import AnalysisResult from "@/components/AnalysisResult";
import ResultActions from "@/components/ResultActions";
import SafetyNotice from "@/components/SafetyNotice";
import StopLossNotice from "@/components/StopLossNotice";
import ErrorNotice from "@/components/ErrorNotice";
import { ApiError, analyze, validateIntake } from "@/lib/api";
import { clearResult, loadResult, saveResult } from "@/lib/storage";
import type {
  AnalyzeRequest,
  CrisisResponse,
  IntakeValidateRequest,
  OkResponse,
  StopLossResponse,
} from "@/lib/types";

type View =
  | { kind: "intake"; notice?: string }
  | { kind: "analyzing" }
  | { kind: "result"; data: OkResponse }
  | { kind: "safety"; data: CrisisResponse }
  | { kind: "stop_loss"; data: StopLossResponse }
  | { kind: "error"; message: string; retryable: boolean; input: AnalyzeRequest };

export default function HomePage() {
  const [view, setView] = useState<View>({ kind: "intake" });

  useEffect(() => {
    const saved = loadResult();
    if (saved) {
      setView({ kind: "result", data: saved });
    }
  }, []);

  async function runAnalysis(input: AnalyzeRequest): Promise<void> {
    setView({ kind: "analyzing" });
    try {
      const data = await analyze(input);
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
    } catch (error) {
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
      await runAnalysis({ facts: input.facts, thoughts: input.thoughts });
    } catch (error) {
      if (error instanceof ApiError) {
        setView({
          kind: "error",
          message: error.message,
          retryable: error.retryable,
          input: { facts: input.facts, thoughts: input.thoughts },
        });
        return;
      }
      setView({
        kind: "error",
        message: "请求失败，请稍后重试。",
        retryable: true,
        input: { facts: input.facts, thoughts: input.thoughts },
      });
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

      {view.kind === "analyzing" ? (
        <section className="state-panel" data-testid="analyzing" aria-live="polite">
          <h2>正在分析</h2>
          <p>正在提取事实、生成替代视角并收束为一个行动，请稍候。</p>
        </section>
      ) : null}

      {view.kind === "result" ? (
        <>
          <AnalysisResult data={view.data} />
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
              clearResult();
              setView({ kind: "intake" });
            }}
          />
        </>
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

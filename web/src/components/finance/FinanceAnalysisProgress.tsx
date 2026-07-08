"use client";

import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, Circle, Loader2, XCircle } from "lucide-react";
import type { FinanceAnalysisResult } from "@/types/finance";

const PIPELINE_STEPS = [
  "Consolidate registers & Business Line",
  "Enrich with customer catalog",
  "Sync QuickBooks",
  "Rebuild QuickBooks analytics",
  "Sync Primus",
  "Budget Compliance view",
];

type FinanceAnalysisProgressProps = {
  running: boolean;
  result: FinanceAnalysisResult | null;
  error: string | null;
};

type StepStatus = "pending" | "running" | "completed" | "error";

type PipelineStepView = {
  label: string;
  status: StepStatus;
  errorMessage?: string | null;
};

function mapPipelineStatus(raw: string | undefined): StepStatus {
  if (raw === "completed") return "completed";
  if (raw === "running") return "running";
  if (raw === "error") return "error";
  if (raw === "skipped") return "completed";
  return "pending";
}

export default function FinanceAnalysisProgress({
  running,
  result,
  error,
}: FinanceAnalysisProgressProps) {
  const [simIndex, setSimIndex] = useState(0);

  useEffect(() => {
    if (!running) {
      setSimIndex(0);
      return;
    }
    const timer = setInterval(() => {
      setSimIndex((i) => Math.min(i + 1, PIPELINE_STEPS.length - 1));
    }, 1400);
    return () => clearInterval(timer);
  }, [running]);

  const steps = useMemo((): PipelineStepView[] => {
    const pipelineSteps =
      (result?.pipeline?.steps as Array<{
        label?: string;
        status?: string;
        error_message?: string | null;
      }>) ?? [];
    if (pipelineSteps.length > 0) {
      return pipelineSteps.map((s) => ({
        label: s.label ?? "Step",
        status: mapPipelineStatus(s.status),
        errorMessage: s.error_message,
      }));
    }
    return PIPELINE_STEPS.map((label, idx) => ({
      label,
      status: running
        ? idx < simIndex
          ? ("completed" as StepStatus)
          : idx === simIndex
            ? ("running" as StepStatus)
            : ("pending" as StepStatus)
        : ("pending" as StepStatus),
    }));
  }, [result, running, simIndex]);

  if (!running && !result && !error) return null;

  return (
    <div className="glass-card overflow-hidden border border-quick-yellow/20">
      <div className="border-b border-white/5 bg-quick-yellow/5 px-4 py-3">
        <div className="flex items-center gap-3">
          {running && (
            <Loader2 className="h-5 w-5 shrink-0 animate-spin text-quick-yellow" />
          )}
          <div>
            <p className="text-sm font-semibold text-white">
              {running ? "Running analysis pipeline…" : error ? "Analysis failed" : "Analysis completed"}
            </p>
            {running && (
              <p className="text-xs text-quick-gray-light">Updating QuickBooks, Primus and compliance views</p>
            )}
          </div>
        </div>
        {running && (
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full bg-gradient-to-r from-quick-yellow to-emerald-400 transition-all duration-700 ease-out"
              style={{ width: `${Math.min(95, ((simIndex + 1) / PIPELINE_STEPS.length) * 100)}%` }}
            />
          </div>
        )}
      </div>

      <ul className="max-h-72 space-y-1 overflow-y-auto px-4 py-3">
        {steps.map((step) => (
          <li key={step.label} className="py-1.5 text-sm">
            <div className="flex items-start gap-2.5">
              <StepIcon status={step.status} />
              <div className="min-w-0">
                <span
                  className={
                    step.status === "running"
                      ? "font-medium text-quick-yellow"
                      : step.status === "completed"
                        ? "text-quick-gray-light"
                        : step.status === "error"
                          ? "font-medium text-red-300"
                          : "text-quick-gray-light/60"
                  }
                >
                  {step.label}
                </span>
                {step.status === "error" && step.errorMessage && (
                  <p className="mt-0.5 text-xs text-red-300/90">{step.errorMessage}</p>
                )}
              </div>
            </div>
          </li>
        ))}
      </ul>

      {error && (
        <div className="border-t border-red-400/20 bg-red-400/5 px-4 py-3 text-sm text-red-300 whitespace-pre-line">
          {error}
        </div>
      )}
      {result && !running && (
        <div className="border-t border-emerald-400/20 bg-emerald-400/5 px-4 py-3 text-sm text-emerald-200">
          QuickBooks rows synced: {result.insertedQuickbooks.toLocaleString()}
        </div>
      )}
    </div>
  );
}

function StepIcon({ status }: { status: StepStatus }) {
  if (status === "running") {
    return <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-quick-yellow" />;
  }
  if (status === "completed") {
    return <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />;
  }
  if (status === "error") {
    return <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />;
  }
  return <Circle className="mt-0.5 h-4 w-4 shrink-0 text-white/20" />;
}

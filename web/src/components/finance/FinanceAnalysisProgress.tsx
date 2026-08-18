"use client";

import { CheckCircle2, Circle, Loader2, XCircle } from "lucide-react";
import type { FinanceAnalysisResult } from "@/types/finance";

type FinanceAnalysisProgressProps = {
  running: boolean;
  result: FinanceAnalysisResult | null;
  error: string | null;
  statusMessage?: string;
};

type StepStatus = "pending" | "running" | "completed" | "error";

type PipelineStepView = {
  key: string;
  label: string;
  status: StepStatus;
  errorMessage?: string | null;
};

function mapPipelineStatus(raw: string | undefined): StepStatus {
  if (raw === "completed" || raw === "skipped") return "completed";
  if (raw === "running") return "running";
  if (raw === "error") return "error";
  return "pending";
}

export default function FinanceAnalysisProgress({
  running,
  result,
  error,
  statusMessage,
}: FinanceAnalysisProgressProps) {
  const pipelineSteps =
    (result?.pipeline?.steps as Array<{
      key?: string;
      label?: string;
      status?: string;
      error_message?: string | null;
    }>) ?? [];

  const steps: PipelineStepView[] = pipelineSteps.map((s, index) => ({
    key: s.key || `step-${index}`,
    label: s.label ?? "Step",
    status: mapPipelineStatus(s.status),
    errorMessage: s.error_message,
  }));

  const completed = steps.filter((s) => s.status === "completed").length;
  const barPct = running
    ? Math.min(95, steps.length ? (completed / steps.length) * 100 : 8)
    : 100;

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
            <p className="text-xs text-quick-gray-light">
              {running
                ? statusMessage || "You can leave this page; the job keeps running."
                : error
                  ? "Review the failed step and try again."
                  : "QuickBooks, Primus and compliance views updated."}
            </p>
          </div>
        </div>
        {running && (
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full bg-gradient-to-r from-quick-yellow to-emerald-400 transition-all duration-700 ease-out"
              style={{ width: `${barPct}%` }}
            />
          </div>
        )}
      </div>

      {steps.length > 0 && (
        <ul className="max-h-72 space-y-1 overflow-y-auto px-4 py-3">
          {steps.map((step) => (
            <li key={step.key} className="py-1.5 text-sm">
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
      )}

      {error && (
        <div className="border-t border-red-400/20 bg-red-400/5 px-4 py-3 text-sm text-red-300 whitespace-pre-line">
          {error}
        </div>
      )}
      {result && !running && !error && (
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

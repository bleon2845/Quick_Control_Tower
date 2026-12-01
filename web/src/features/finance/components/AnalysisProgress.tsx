"use client";

import { CheckCircle2, Circle, Loader2, XCircle } from "lucide-react";
import type { FinanceAnalysisResult } from "@/types/finance";

type AnalysisProgressProps = {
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

export function AnalysisProgress({ running, result, error, statusMessage }: AnalysisProgressProps) {
  const pipelineSteps =
    (result?.pipeline?.steps as Array<{
      key?: string;
      label?: string;
      status?: string;
      error_message?: string | null;
    }>) ?? [];

  const steps: PipelineStepView[] = pipelineSteps.map((step, index) => ({
    key: step.key || `step-${index}`,
    label: step.label ?? "Step",
    status: mapPipelineStatus(step.status),
    errorMessage: step.error_message,
  }));

  const completed = steps.filter((step) => step.status === "completed").length;
  const barPct = running ? Math.min(95, steps.length ? (completed / steps.length) * 100 : 8) : 100;

  if (!running && !result && !error) return null;

  return (
    <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1">
      <div className="border-b border-cabina-b1 bg-cabina-s2 px-4 py-3">
        <div className="flex items-center gap-3">
          {running ? <Loader2 className="h-5 w-5 shrink-0 animate-spin text-cabina-y-ink" /> : null}
          <div>
            <p className="text-sm font-semibold text-cabina-t1">
              {running ? "Running analysis pipeline…" : error ? "Analysis failed" : "Analysis completed"}
            </p>
            <p className="text-xs text-cabina-t2">
              {running
                ? statusMessage || "You can leave this page; the job keeps running."
                : error
                  ? "Review the failed step and try again."
                  : "QuickBooks, Primus and compliance views updated."}
            </p>
          </div>
        </div>
        {running ? (
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-cabina-s3">
            <div className="h-full rounded-full bg-cabina-y transition-all duration-700 ease-out" style={{ width: `${barPct}%` }} />
          </div>
        ) : null}
      </div>

      {steps.length > 0 ? (
        <ul className="max-h-72 space-y-1 overflow-y-auto px-4 py-3">
          {steps.map((step) => (
            <li key={step.key} className="py-1.5 text-sm">
              <div className="flex items-start gap-2.5">
                <StepIcon status={step.status} />
                <div className="min-w-0">
                  <span
                    className={
                      step.status === "running"
                        ? "font-medium text-cabina-y-ink"
                        : step.status === "completed"
                          ? "text-cabina-t2"
                          : step.status === "error"
                            ? "font-medium text-cabina-neg"
                            : "text-cabina-t3"
                    }
                  >
                    {step.label}
                  </span>
                  {step.status === "error" && step.errorMessage ? (
                    <p className="mt-0.5 text-xs text-cabina-neg">{step.errorMessage}</p>
                  ) : null}
                </div>
              </div>
            </li>
          ))}
        </ul>
      ) : null}

      {error ? (
        <div className="whitespace-pre-line border-t border-cabina-neg/20 bg-cabina-neg/5 px-4 py-3 text-sm text-cabina-neg">
          {error}
        </div>
      ) : null}
      {result && !running && !error ? (
        <div className="border-t border-cabina-pos/20 bg-cabina-pos/5 px-4 py-3 text-sm text-cabina-pos">
          QuickBooks rows synced: {result.insertedQuickbooks.toLocaleString()}
        </div>
      ) : null}
    </div>
  );
}

function StepIcon({ status }: { status: StepStatus }) {
  if (status === "running") return <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-cabina-y-ink" />;
  if (status === "completed") return <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-cabina-pos" />;
  if (status === "error") return <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-cabina-neg" />;
  return <Circle className="mt-0.5 h-4 w-4 shrink-0 text-cabina-t3" />;
}

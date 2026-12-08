"use client";

import {
  REQUEST_FORM_STEPS,
  type RequestStepKey,
} from "@/features/yms/model/request-form";
import { fillTemplate } from "@/features/yms/model/format";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type CheckpointItem = {
  key: RequestStepKey;
  label: string;
  value: string;
  state: "active" | "complete" | "pending";
  clickable: boolean;
};

type RequestCheckpointsProps = {
  items: CheckpointItem[];
  completeCount: number;
  allComplete: boolean;
  onSelect: (key: RequestStepKey) => void;
  onReview: () => void;
};

function CheckIcon() {
  return (
    <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" aria-hidden="true" fill="none">
      <path
        d="M3.5 8.5 L6.5 11.5 L12.5 4.5"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function RequestCheckpoints({
  items,
  completeCount,
  allComplete,
  onSelect,
  onReview,
}: RequestCheckpointsProps) {
  const { t } = useTranslation();
  const total = REQUEST_FORM_STEPS.length;
  const active = items.find((item) => item.state === "active");
  const pct = Math.round((completeCount / total) * 100);

  return (
    <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <ol className="flex min-w-0 flex-1 items-start gap-0 overflow-x-auto">
          {items.map((item, index) => {
            const prevComplete = index > 0 && items[index - 1].state === "complete";
            const lineTone =
              item.state === "complete" || prevComplete ? "bg-cabina-t1" : "bg-cabina-b1";
            return (
              <li key={item.key} className="flex min-w-0 flex-1 items-start">
                {index > 0 ? (
                  <div className={`mt-3.5 h-0.5 w-full min-w-3 shrink ${lineTone}`} aria-hidden="true" />
                ) : null}
                <button
                  type="button"
                  disabled={!item.clickable}
                  aria-current={item.state === "active" ? "step" : undefined}
                  onClick={() => item.clickable && onSelect(item.key)}
                  className={`flex w-[4.75rem] shrink-0 flex-col items-center gap-1.5 text-center sm:w-auto sm:min-w-[5.5rem] sm:max-w-[7.5rem] ${
                    item.clickable ? cabinaFocus : "cursor-default"
                  }`}
                >
                  <span
                    className={`flex h-7 w-7 items-center justify-center rounded-full text-[12px] font-semibold ${
                      item.state === "active"
                        ? "bg-cabina-y text-cabina-on-y"
                        : item.state === "complete"
                          ? "bg-cabina-t1 text-cabina-s1"
                          : "border border-cabina-b2 bg-cabina-s1 text-cabina-t2"
                    }`}
                  >
                    {item.state === "complete" ? <CheckIcon /> : index + 1}
                  </span>
                  <span className="hidden w-full sm:block">
                    <span className="block truncate text-[13px] font-semibold text-cabina-t1">
                      {item.label}
                    </span>
                    <span className="mt-0.5 block truncate text-[12px] text-cabina-t2">{item.value}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>

        <div className="flex w-full shrink-0 flex-col gap-2 sm:max-w-xs lg:w-56">
          <div
            className="h-1.5 overflow-hidden rounded-full bg-cabina-s3"
            role="progressbar"
            aria-valuenow={pct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={t("yms.form.sectionsProgress")}
          >
            <div className="h-full rounded-full bg-cabina-y" style={{ width: `${pct}%` }} />
          </div>
          <p className="font-mono text-[11px] uppercase tracking-[0.04em] text-cabina-t2">
            {fillTemplate(t("yms.form.sectionsComplete"), { n: completeCount, total })}
          </p>
          <Button type="button" variant="primary" disabled={!allComplete} onClick={onReview}>
            {t("yms.form.reviewAndSubmit")}
          </Button>
        </div>
      </div>

      {active ? (
        <p className="mt-3 text-[13px] font-semibold text-cabina-t1 sm:hidden">{active.label}</p>
      ) : null}
    </section>
  );
}

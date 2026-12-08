"use client";

import { useRef } from "react";
import { handleRadiogroupKeyDown, radiogroupTabIndex } from "@/features/yms/model/radiogroup-keyboard";
import { Button } from "@/shared/ui/button";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { QLoader } from "@/shared/ui/q-loader";

export type TimeChipsStatus = "pending" | "error" | "success";

type TimeChipsProps = {
  id: string;
  label: string;
  options: Array<{ value: string; label: string }>;
  value: string | null;
  /** Estado crudo de la query (sin retraso). */
  status: TimeChipsStatus;
  /** true solo cuando useDelayedLoading ya muestra el loader. */
  showLoader: boolean;
  loadingLabel: string;
  emptyLabel: string;
  loadErrorLabel: string;
  retryLabel: string;
  error?: string;
  disabled?: boolean;
  onChange: (value: string) => void;
  onRetry: () => void;
};

export function TimeChips({
  id,
  label,
  options,
  value,
  status,
  showLoader,
  loadingLabel,
  emptyLabel,
  loadErrorLabel,
  retryLabel,
  error,
  disabled = false,
  onChange,
  onRetry,
}: TimeChipsProps) {
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const errorId = error ? `${id}-error` : undefined;
  const selectedIndex = options.findIndex((option) => option.value === value);

  return (
    <div>
      <p id={`${id}-label`} className="mb-2 text-[13px] font-semibold text-cabina-t2">
        {label}
        <span className="text-cabina-neg"> *</span>
      </p>
      {status === "pending" ? (
        showLoader ? (
          <span
            id={id}
            role="status"
            aria-live="polite"
            aria-busy="true"
            className="inline-flex h-9 items-center gap-2 text-[13px] text-cabina-t2"
          >
            <QLoader size="sm" />
            <span>{loadingLabel}</span>
          </span>
        ) : (
          <span id={id} className="block h-9" aria-hidden="true" />
        )
      ) : status === "error" ? (
        <div
          id={id}
          className="rounded-lg border border-cabina-neg bg-[var(--wash-hot)] px-3 py-2"
          role="alert"
        >
          <p className="text-[13px] text-cabina-neg">{loadErrorLabel}</p>
          <Button type="button" variant="secondary" className="mt-2" onClick={onRetry}>
            {retryLabel}
          </Button>
        </div>
      ) : options.length === 0 ? (
        <p className="rounded-lg border border-cabina-b2 bg-cabina-s2 px-3 py-2 text-[13px] text-cabina-t2">
          {emptyLabel}
        </p>
      ) : (
        <div
          id={id}
          role="radiogroup"
          aria-labelledby={`${id}-label`}
          aria-describedby={errorId}
          className="grid grid-cols-[repeat(auto-fill,minmax(4.5rem,1fr))] gap-2"
        >
          {options.map((option, index) => {
            const checked = value === option.value;
            return (
              <button
                key={option.value}
                ref={(node) => {
                  refs.current[index] = node;
                }}
                type="button"
                role="radio"
                aria-checked={checked}
                tabIndex={radiogroupTabIndex(index, selectedIndex, selectedIndex >= 0)}
                disabled={disabled}
                onClick={() => onChange(option.value)}
                onKeyDown={(event) =>
                  handleRadiogroupKeyDown(
                    event,
                    index,
                    options.length,
                    (next) => refs.current[next]?.focus(),
                    (next) => onChange(options[next].value),
                  )
                }
                className={`h-9 rounded-lg border px-2 font-mono text-[12px] font-semibold transition ${cabinaFocus} ${
                  checked
                    ? "border-cabina-y bg-cabina-y text-cabina-on-y"
                    : "border-cabina-b2 bg-cabina-s1 text-cabina-t1 hover:bg-cabina-s2"
                }`}
              >
                {option.label}
              </button>
            );
          })}
        </div>
      )}
      {error ? (
        <p id={errorId} className="mt-1 text-[13px] text-cabina-neg" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

import type { CSSProperties } from "react";
import "./q-loader.css";

/** Aproximación del logo; reemplazar por el vector oficial cuando mercadeo lo entregue. */
export const Q_LOADER_BOLT_PATH = "M34 34 L80 62 L74 70 L108 106 L62 78 L68 70 Z";

type QLoaderSize = "lg" | "md" | "sm";

type QLoaderProps = {
  size: QLoaderSize;
  label?: string;
  hint?: string;
  /** Color de la superficie que el rayo recorta. Por defecto, var(--s1). */
  surface?: string;
};

const BOX: Record<QLoaderSize, string> = {
  lg: "h-[120px] w-[120px]",
  md: "h-14 w-14",
  sm: "h-[18px] w-[18px]",
};

export function QLoader({ size, label, hint, surface }: QLoaderProps) {
  const named = Boolean(label);
  const style = surface ? ({ "--qct-loader-surface": surface } as CSSProperties) : undefined;

  return (
    <span
      className="inline-flex flex-col items-center"
      style={style}
      role={named ? "status" : undefined}
      aria-live={named ? "polite" : undefined}
      aria-hidden={named ? undefined : true}
    >
      <svg aria-hidden="true" viewBox="0 0 120 120" className={BOX[size]} fill="none">
        {size === "sm" ? (
          <>
            <circle className="qct-loader-track-sm" cx="60" cy="60" r="46" strokeWidth="12" />
            <circle
              className="qct-loader-arc qct-loader-arc-sm"
              cx="60"
              cy="60"
              r="46"
              strokeWidth="12"
              strokeDasharray="72 217"
              strokeLinecap="round"
            />
          </>
        ) : (
          <>
            <circle className="qct-loader-track" cx="60" cy="60" r="46" strokeWidth="12" />
            <circle
              className="qct-loader-arc qct-loader-arc-lg"
              cx="60"
              cy="60"
              r="46"
              strokeWidth="12"
              strokeDasharray="72 217"
              strokeLinecap="round"
            />
            <path className="qct-loader-bolt" d={Q_LOADER_BOLT_PATH} />
          </>
        )}
      </svg>
      {label ? (
        <span
          className={
            size === "lg"
              ? "mt-3 flex items-center font-mono text-[13px] text-cabina-t1"
              : "mt-2 block text-center font-mono text-[11.5px] text-cabina-t2"
          }
        >
          {label}
          {size === "lg" ? <span className="qct-loader-caret" aria-hidden="true" /> : null}
        </span>
      ) : null}
      {hint ? <span className="mt-1 block text-center font-mono text-[12px] text-cabina-t3">{hint}</span> : null}
    </span>
  );
}

import type { ReactNode } from "react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type EmptyStateProps = {
  title: string;
  detail: string;
};

export function EmptyState({ title, detail }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center px-6 py-10 text-center">
      <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-cabina-s3 text-[18px] text-cabina-t3" aria-hidden>
        ·
      </span>
      <p className="mt-3 text-[13.5px] font-semibold text-cabina-t1">{title}</p>
      <p className="mt-1 max-w-sm text-[12.5px] text-cabina-t2">{detail}</p>
    </div>
  );
}

type ErrorStateProps = {
  title: string;
  detail: string;
  retryLabel: string;
  onRetry: () => void;
};

export function ErrorState({ title, detail, retryLabel, onRetry }: ErrorStateProps) {
  return (
    <div className="cabina-error m-4 rounded-lg border px-4 py-3" role="alert">
      <p className="text-[13.5px] font-semibold">{title}</p>
      <p className="mt-1 text-[12.5px]">{detail}</p>
      <button
        type="button"
        onClick={onRetry}
        className={`mt-3 h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1 ${cabinaFocus}`}
      >
        {retryLabel}
      </button>
    </div>
  );
}

export function BlockSkeleton({ children }: { children?: ReactNode }) {
  return (
    <div className="animate-pulse space-y-3 p-4" aria-hidden>
      {children ?? (
        <>
          <div className="h-4 w-1/3 rounded bg-cabina-s3" />
          <div className="h-24 rounded bg-cabina-s3" />
        </>
      )}
    </div>
  );
}

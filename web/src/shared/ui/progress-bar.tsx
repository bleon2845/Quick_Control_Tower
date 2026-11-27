"use client";

import { useEffect, useRef, useState } from "react";

function progressPct(done: number, total: number): number {
  if (total <= 0) return 0;
  return Math.min(100, Math.round((done / total) * 100));
}

type ProgressBarProps = {
  done: number;
  total: number;
  message?: string;
  label: string;
  countLabel: string;
};

export function ProgressBar({ done, total, message, label, countLabel }: ProgressBarProps) {
  const pct = progressPct(done, total);
  const bucket = Math.floor(pct / 10);
  const [announced, setAnnounced] = useState("");
  const bucketRef = useRef<number | null>(null);
  const messageRef = useRef<string | undefined>(undefined);

  useEffect(() => {
    if (bucketRef.current === bucket && messageRef.current === message) return;
    bucketRef.current = bucket;
    messageRef.current = message;
    setAnnounced(message ? `${message} ${countLabel}` : countLabel);
  }, [bucket, countLabel, message]);

  return (
    <div className="space-y-2">
      <p className="sr-only" aria-live="polite">
        {announced}
      </p>
      {message ? <p className="text-[13px] text-cabina-t2">{message}</p> : null}
      <div
        className="h-1.5 overflow-hidden rounded-full bg-cabina-s3"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label}
      >
        <div
          className="h-full rounded-full bg-cabina-y transition-[width] duration-300 motion-reduce:transition-none"
          style={{ width: `${pct}%` }}
        />
      </div>
      <p className="text-[12px] tabular-nums text-cabina-t2">{countLabel}</p>
    </div>
  );
}

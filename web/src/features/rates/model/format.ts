import type { BadgeTone } from "@/shared/ui/status-badge";
import type { RatesQuoteRun } from "@/types/rates";

export function formatCount(value: number, locale: string): string {
  return value.toLocaleString(locale === "es" ? "es" : "en-US");
}

export function formatRatesStamp(iso: string | null, locale: string): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  const tag = locale === "es" ? "es" : "en-US";
  const day = new Intl.DateTimeFormat(tag, { month: "short", day: "numeric", year: "numeric" }).format(date);
  const time = new Intl.DateTimeFormat(tag, {
    hour: "numeric",
    minute: "2-digit",
    hour12: locale !== "es",
  }).format(date);
  return `${day}, ${time}`;
}

export function progressPct(done: number, total: number): number {
  if (total <= 0) return 0;
  return Math.min(100, Math.round((done / total) * 100));
}

export function runStatusTone(status: string): BadgeTone {
  if (status === "success") return "pos";
  if (status === "error") return "neg";
  if (status === "running") return "info";
  return "n";
}

export function latestRun(runs: RatesQuoteRun[], runType: string): RatesQuoteRun | null {
  return runs.find((run) => run.runType === runType) ?? null;
}

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function isConnectionError(error: unknown): boolean {
  if (!(error instanceof Error)) return false;
  const message = error.message.toLowerCase();
  return (
    error instanceof TypeError ||
    message.includes("no response body") ||
    message.includes("failed to fetch") ||
    message.includes("network") ||
    message.includes("cannot reach api")
  );
}

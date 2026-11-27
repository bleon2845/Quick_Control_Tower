import type { BadgeTone } from "@/shared/ui/status-badge";
import type { EtlHealth } from "@/types/etl-status";

export const HEALTH_TONE: Record<EtlHealth, BadgeTone> = {
  ok: "pos",
  stale: "warn",
  error: "neg",
  never_run: "n",
};

export function runTone(status: string): BadgeTone {
  if (status === "success") return "pos";
  if (status === "error") return "neg";
  if (status === "running") return "info";
  return "n";
}

export function formatRows(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US").format(value);
}

export function formatDuration(startedAt: string | null, finishedAt: string | null): string {
  if (!startedAt || !finishedAt) return "—";
  const ms = Date.parse(finishedAt) - Date.parse(startedAt);
  if (!Number.isFinite(ms) || ms < 0) return "—";
  const minutes = ms / 60_000;
  if (minutes < 60) return `${minutes.toFixed(1)} min`;
  return `${(minutes / 60).toFixed(1)} h`;
}

export function truncateError(value: string, max = 72): string {
  if (value.length <= max) return value;
  return `${value.slice(0, max - 1)}…`;
}

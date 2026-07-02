import type { KpiFilterState } from "@/types/kpi";

export function kpiApiMode(): "default" | "snapshot" {
  const mode = process.env.NEXT_PUBLIC_KPI_API_MODE?.toLowerCase();
  return mode === "snapshot" ? "snapshot" : "default";
}

type SseHandler = (payload: unknown) => void;

function parseSseBlock(block: string): { event: string; data: string } | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (!dataLines.length) return null;
  return { event, data: dataLines.join("\n") };
}

export async function consumeKpiStream(
  url: string,
  init: RequestInit,
  handlers: Record<string, SseHandler>,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(url, { ...init, signal });
  if (!res.ok) {
    let message = "Request failed";
    try {
      const body = await res.json();
      message = typeof body.detail === "string" ? body.detail : message;
    } catch {
      /* ignore */
    }
    throw new Error(message);
  }

  const reader = res.body?.getReader();
  if (!reader) throw new Error("Streaming not supported");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";

    for (const part of parts) {
      const parsed = parseSseBlock(part.trim());
      if (!parsed) continue;
      try {
        const payload = JSON.parse(parsed.data);
        handlers[parsed.event]?.(payload);
      } catch {
        /* ignore malformed chunk */
      }
    }
  }
}

export function kpiStreamUrl(
  dataset: "inbound" | "outbound",
  filters: KpiFilterState,
  extra?: Record<string, string>,
): string {
  const params = new URLSearchParams({
    year: filters.year,
    month: filters.month,
    period: filters.period,
    client: filters.client,
    ...extra,
  });
  const base = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
  const streamPath =
    kpiApiMode() === "snapshot"
      ? `/api/kpi/${dataset}/snapshot/stream`
      : `/api/kpi/${dataset}/stream`;
  return `${base}${streamPath}?${params.toString()}`;
}

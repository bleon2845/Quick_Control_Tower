import type { KpiFilterState } from "@/types/kpi";
import type { KpiDataset } from "@/lib/kpiQueryKeys";
import { resolveApiBaseUrl } from "@/lib/apiBase";

export function kpiApiMode(dataset?: KpiDataset): "default" | "snapshot" {
  const mode = process.env.NEXT_PUBLIC_KPI_API_MODE?.toLowerCase();
  if (dataset === "outbound") {
    return mode === "default" ? "default" : "snapshot";
  }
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
  let res: Response;
  try {
    res = await fetch(url, { ...init, signal });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new Error(`Cannot reach API at ${url}`);
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as {
        detail?: string | { message?: string };
      };
      if (typeof body.detail === "string") message = body.detail;
      else if (body.detail && typeof body.detail.message === "string") {
        message = body.detail.message;
      }
    } catch {
      /* keep status in the message */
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
    period: "All",
    client: filters.client,
    ...extra,
  });
  const base = resolveApiBaseUrl();
  const streamPath =
    kpiApiMode(dataset) === "snapshot"
      ? `/api/kpi/${dataset}/snapshot/stream`
      : `/api/kpi/${dataset}/stream`;
  return `${base}${streamPath}?${params.toString()}`;
}

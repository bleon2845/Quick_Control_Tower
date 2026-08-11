import { consumeKpiStream } from "@/lib/kpiStream";
import { commercialStreamUrl } from "@/lib/commercialStream";
import type { CommercialFilterState } from "@/types/commercial";

export type CommercialStreamPhase = "idle" | "summary" | "charts" | "tables_meta" | "done";

export async function fetchCommercialStream<T>(
  opts: {
    /** @deprecated Cookie session only; kept for call-site compatibility. */
    token?: string | null;
    filters: CommercialFilterState;
    mergePayload: (acc: Partial<T>, event: string, payload: unknown) => Partial<T>;
    signal?: AbortSignal;
    onProgress?: (phase: CommercialStreamPhase, partial: Partial<T>) => void;
  },
): Promise<T> {
  const url = commercialStreamUrl(opts.filters);
  let acc: Partial<T> = {};

  await consumeKpiStream(
    url,
    {
      credentials: "include",
    },
    {
      summary: (payload) => {
        acc = opts.mergePayload(acc, "summary", payload);
        opts.onProgress?.("summary", acc);
      },
      charts: (payload) => {
        acc = opts.mergePayload(acc, "charts", payload);
        opts.onProgress?.("charts", acc);
      },
      tables_meta: (payload) => {
        acc = opts.mergePayload(acc, "tables_meta", payload);
        opts.onProgress?.("tables_meta", acc);
      },
      done: () => {
        opts.onProgress?.("done", acc);
      },
    },
    opts.signal,
  );

  return acc as T;
}

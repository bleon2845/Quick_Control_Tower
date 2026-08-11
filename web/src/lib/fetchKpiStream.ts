import { consumeKpiStream, kpiStreamUrl } from "@/lib/kpiStream";
import type { KpiFilterState } from "@/types/kpi";
import type { KpiDataset } from "@/lib/kpiQueryKeys";

export type KpiStreamPhase = "idle" | "summary" | "charts" | "tables_meta" | "done";

export type KpiStreamProgress = {
  phase: KpiStreamPhase;
  partial: unknown;
};

export async function fetchKpiStream<T>(
  opts: {
    /** @deprecated Cookie session only; kept for call-site compatibility. */
    token?: string | null;
    dataset: KpiDataset;
    filters: KpiFilterState;
    streamExtra?: Record<string, string>;
    mergePayload: (acc: Partial<T>, event: string, payload: unknown) => Partial<T>;
    signal?: AbortSignal;
    onProgress?: (progress: KpiStreamProgress) => void;
  },
): Promise<T> {
  const url = kpiStreamUrl(opts.dataset, opts.filters, opts.streamExtra);
  let acc: Partial<T> = {};

  await consumeKpiStream(
    url,
    {
      credentials: "include",
    },
    {
      summary: (payload) => {
        acc = opts.mergePayload(acc, "summary", payload);
        opts.onProgress?.({ phase: "summary", partial: acc });
      },
      charts: (payload) => {
        acc = opts.mergePayload(acc, "charts", payload);
        opts.onProgress?.({ phase: "charts", partial: acc });
      },
      tables_meta: (payload) => {
        acc = opts.mergePayload(acc, "tables_meta", payload);
        opts.onProgress?.({ phase: "tables_meta", partial: acc });
      },
      done: () => {
        opts.onProgress?.({ phase: "done", partial: acc });
      },
    },
    opts.signal,
  );

  return acc as T;
}

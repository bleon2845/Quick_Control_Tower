import { consumeKpiStream } from "@/lib/kpiStream";
import { brokerageStreamUrl } from "@/lib/brokerageStream";
import type { BrokerageDashboard, BrokerageFilterState } from "@/types/brokerage";

export type BrokerageStreamPhase = "idle" | "summary" | "charts" | "tables" | "done";

export async function fetchBrokerageStream(opts: {
  filters: BrokerageFilterState;
  mergePayload: (
    acc: Partial<BrokerageDashboard>,
    event: string,
    payload: unknown,
  ) => Partial<BrokerageDashboard>;
  signal?: AbortSignal;
  onProgress?: (phase: BrokerageStreamPhase, partial: Partial<BrokerageDashboard>) => void;
}): Promise<BrokerageDashboard> {
  const url = brokerageStreamUrl(opts.filters);
  let acc: Partial<BrokerageDashboard> = {};

  await consumeKpiStream(
    url,
    { credentials: "include" },
    {
      summary: (payload) => {
        acc = opts.mergePayload(acc, "summary", payload);
        opts.onProgress?.("summary", acc);
      },
      charts: (payload) => {
        acc = opts.mergePayload(acc, "charts", payload);
        opts.onProgress?.("charts", acc);
      },
      tables: (payload) => {
        acc = opts.mergePayload(acc, "tables", payload);
        opts.onProgress?.("tables", acc);
      },
      done: () => {
        opts.onProgress?.("done", acc);
      },
    },
    opts.signal,
  );

  return acc as BrokerageDashboard;
}

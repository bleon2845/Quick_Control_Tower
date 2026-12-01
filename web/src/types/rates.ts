export type CarrierFilter = "Todos" | "FedEx";

export type RatesOperationMode = "immediate" | "master";

export interface RatesQuoteRun {
  id: number;
  label: string;
  runType: string;
  carrierFilter: string;
  status: string;
  inputRowCount: number;
  quoteRowCount: number;
  startedAt: string;
  completedAt: string | null;
  errorMessage: string | null;
}

export interface RatesMeta {
  masterRowCount: number;
  runs: RatesQuoteRun[];
}

export interface RatesPreviewResult {
  rowCount: number;
  preview: Record<string, unknown>[];
  columns: string[];
}

export interface RatesProgressEvent {
  done: number;
  total: number;
  pct?: number | null;
  message?: string;
}

export interface RatesImmediateComplete {
  runId: number;
  inputRowCount: number;
  quoteRowCount: number;
  preview: Record<string, unknown>[];
  exportFilename: string;
}

export interface RatesMasterComplete {
  rows: number;
  rowCount: number;
}

export interface RatesWeeklyComplete {
  runId: number;
  inputRowCount: number;
  quoteRowCount: number;
}

export interface FedExValidationResult {
  status: string;
  carrier_account_id?: string;
  description?: string;
}

export type RatesSseHandler = (
  event: "progress" | "complete" | "error",
  data: RatesProgressEvent | RatesImmediateComplete | RatesMasterComplete | RatesWeeklyComplete | { message: string },
) => void;

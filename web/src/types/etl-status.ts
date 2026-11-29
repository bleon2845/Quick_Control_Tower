export type EtlHealth = "ok" | "stale" | "error" | "never_run";

export type EtlRun = {
  id?: number;
  pipeline?: string;
  status: string;
  startedAt: string | null;
  finishedAt: string | null;
  durationSeconds?: number | null;
  rowsUpserted: number;
  errorMessage: string | null;
  triggeredBy: string | null;
};

export type EtlLastSuccess = {
  finishedAt: string | null;
  rowsUpserted: number;
  status: string;
};

export type EtlPipelineStatus = {
  pipeline: string;
  labelEs: string;
  labelEn: string;
  intervalHours: number;
  health: EtlHealth;
  lastRun: EtlRun | null;
  lastSuccess: EtlLastSuccess | null;
};

export type EtlStatusResponse = {
  pipelines: EtlPipelineStatus[];
};

export type EtlRunsResponse = {
  days: number;
  runs: EtlRun[];
};

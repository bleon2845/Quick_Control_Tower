export type JobProgress = {
  done: number;
  total: number;
  message: string;
  pipeline: Record<string, unknown> | null;
};

export type JobStatusValue = "queued" | "running" | "succeeded" | "failed";

export type JobStatus = {
  id: string;
  kind: string;
  queue: string;
  status: JobStatusValue;
  progress: JobProgress;
  result: Record<string, unknown> | null;
  error: unknown;
  reused?: boolean;
  uploadKind?: string;
  createdAt: string;
  updatedAt: string;
  startedAt: string | null;
  finishedAt: string | null;
};

export function jobErrorMessage(error: unknown): string {
  if (typeof error === "string" && error.trim()) return error;
  if (error && typeof error === "object" && "message" in error) {
    const message = (error as { message?: unknown }).message;
    if (typeof message === "string" && message.trim()) return message;
  }
  return "Job failed";
}

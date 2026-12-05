import { YmsApiError } from "@/features/yms/model/types";

const NO_RETRY_STATUSES = new Set([403, 404, 503]);
const MAX_RETRIES = 2;

/** React Query `retry`: no reintenta errores definitivos (503, 403, 404). */
export function ymsRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof YmsApiError && NO_RETRY_STATUSES.has(error.status)) return false;
  return failureCount < MAX_RETRIES;
}

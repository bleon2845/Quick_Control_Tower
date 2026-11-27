import { apiGetOperationalOverviewDashboard, apiGetOperationalOverviewHourly } from "@/lib/api";

export function getOperationalOverviewDashboard(client: string, signal?: AbortSignal) {
  return apiGetOperationalOverviewDashboard(null, { client, signal });
}

export function getOperationalOverviewHourly(client: string, signal?: AbortSignal) {
  return apiGetOperationalOverviewHourly({ client, signal });
}

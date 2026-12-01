import { resolveApiBaseUrl } from "@/lib/apiBase";

export interface ClientQuoteRequestPayload {
  client_company_name: string;
  client_email: string;
  preparer_email: string;
  client_phone: string | null;
  origin_state: string;
  origin_city: string;
  origin_zip: string;
  destination_state: string;
  destination_city: string;
  destination_zip: string;
  origin_country: string | null;
  origin_location_name: string | null;
  origin_address: string | null;
  destination_country: string | null;
  destination_location_name: string | null;
  destination_address: string | null;
  drayage_port_side: string | null;
  service_type: string;
  equipment_type: string;
  rate_type: string | null;
  commodity: string | null;
  weight_lb: string | null;
  length_in: string | null;
  width_in: string | null;
  height_in: string | null;
  packaging_type: string;
  packaging_quantity: number;
  special_requirements: string | null;
}

export interface ClientQuoteRequestCreated {
  quote_number: string;
}

export async function apiSubmitClientQuoteRequest(
  payload: ClientQuoteRequestPayload,
): Promise<ClientQuoteRequestCreated> {
  const response = await fetch(`${resolveApiBaseUrl()}/api/public-quotes/requests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = (await response.json()) as { detail?: string };
      if (typeof data.detail === "string" && data.detail) detail = data.detail;
    } catch {
      detail = `Request failed (${response.status})`;
    }
    throw new Error(detail);
  }
  return response.json() as Promise<ClientQuoteRequestCreated>;
}

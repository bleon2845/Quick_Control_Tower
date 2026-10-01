export interface PublicQuoteStateOption {
  code: string;
  name: string;
}

export interface PublicQuotePayload {
  issued_at: string;
  client_company_name: string;
  client_email: string;
  client_phone: string;
  executive_name: string;
  executive_email: string;
  executive_phone: string;
  origin_state: string;
  origin_city: string;
  origin_zip: string;
  destination_state: string;
  destination_city: string;
  destination_zip: string;
  service_type: string;
  equipment_type: string;
  commodity: string;
  weight_lb: string;
  length_in: string | null;
  width_in: string | null;
  height_in: string | null;
  packaging_type: string;
  packaging_quantity: number;
  special_requirements: string | null;
}

export interface PublicQuoteCreated {
  quote_number: string;
  issued_at: string;
  valid_until: string;
}

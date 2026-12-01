export interface PublicQuoteStateOption {
  code: string;
  name: string;
}

export interface PublicQuotePayload {
  issued_at: string;
  client_company_name: string;
  client_email: string;
  preparer_email: string;
  client_phone: string | null;
  customer_not_in_catalog: boolean;
  assigned_bdm: string | null;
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
  cost_amount: string | null;
  sale_amount: string | null;
  quote_status: string;
  service_number: string | null;
  price_confirmed: boolean | null;
  email_subject: string | null;
  client_submitted: boolean;
}

export interface PublicQuoteCreated {
  quote_number: string;
  issued_at: string;
  valid_until: string;
}

export interface PublicQuoteCustomerOption {
  name_customer: string;
  assigned_bdm: string;
}

export interface PublicQuoteCityMatch {
  city: string;
  state_code: string;
  state_name: string;
  zip_count: number;
  zip_code: string;
}

export interface PublicQuotePlaceMatch {
  country: string;
  state_code: string;
  state_name: string;
  city: string;
  zip_code: string;
}

export interface PublicQuoteLocationMatch {
  state_code: string;
  state_name: string;
  city: string;
  zip_code: string;
}

export interface PublicQuotePort {
  country: string;
  state_code: string;
  city: string;
  port_name: string;
  address: string;
  zip_code: string;
}

export interface FreightQuoteNotificationSetting {
  service_type: string;
  message: string;
  recipients: string[];
  updated_at: string | null;
  updated_by: string | null;
}

export interface FreightQuoteListItem {
  quote_number: string;
  issued_at: string;
  preparer_email: string | null;
  client_company_name: string;
  service_type: string;
  origin: string;
  destination: string;
  equipment_type: string;
  cost_amount: string | null;
  sale_amount: string | null;
  quote_status: string | null;
  service_number: string | null;
  email_subject: string | null;
}

export interface FreightQuoteCount {
  key: string;
  count: number;
  sale?: number;
  pct?: number | null;
  salePct?: number | null;
}

export interface FreightQuoteFunnel {
  created: number;
  responded: number;
  open: number;
  cancelled: number;
  createdPct?: number | null;
  respondedPct?: number | null;
  openPct?: number | null;
  cancelledPct?: number | null;
}

export interface FreightQuoteMonthSummary {
  total: number;
  total_sale?: number;
  open?: number;
  by_service: FreightQuoteCount[];
  by_preparer: FreightQuoteCount[];
  by_status: FreightQuoteCount[];
  funnel?: FreightQuoteFunnel | null;
}

export interface FreightQuoteList {
  year: number;
  month: number;
  preparers: string[];
  services: string[];
  summary: FreightQuoteMonthSummary;
  quotes: FreightQuoteListItem[];
}

export interface FreightQuoteDetail {
  quote_number: string;
  issued_at: string;
  valid_until: string;
  client_company_name: string;
  client_email: string;
  preparer_email: string | null;
  client_phone: string | null;
  customer_not_in_catalog: boolean;
  assigned_bdm: string | null;
  origin_state: string;
  origin_city: string;
  origin_zip: string;
  origin_country: string | null;
  origin_location_name: string | null;
  origin_address: string | null;
  destination_state: string;
  destination_city: string;
  destination_zip: string;
  destination_country: string | null;
  destination_location_name: string | null;
  destination_address: string | null;
  drayage_port_side: string | null;
  edited_at: string | null;
  edited_by: string | null;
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
  cost_amount: string | null;
  sale_amount: string | null;
  quote_status: string | null;
  service_number: string | null;
  price_confirmed: boolean | null;
  email_subject: string | null;
}

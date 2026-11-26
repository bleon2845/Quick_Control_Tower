export type ReceivingPriorities = {
  urgent: number;
  p1: number;
  pending: number;
  validate: number;
};

export type ReceivingCard = {
  status_key: string;
  label: string;
  accent: "red" | "yellow" | "green";
  asn_count: number;
  line_count: number;
  units: string;
  average_tiempo_dias: number | null;
  priorities: ReceivingPriorities;
};

export type ReceivingRow = {
  client_id: number;
  client_short_name: string | null;
  asn_id: number;
  asn_item_id: number;
  po_reference: string | null;
  supplier: string | null;
  product_supplier: string | null;
  estimated_delivery: string | null;
  goods_in_type: string | null;
  quantity: string | null;
  status_name: string;
  status_updated_at: string | null;
  status_updated_by: string | null;
  warehouse_id: number | null;
  sku: string | null;
  product_name: string | null;
  ean: string | null;
  upc: string | null;
  quantity_expected: string | null;
  quantity_received: string | null;
  quantity_booked: string | null;
  on_order: string | null;
  sscc_number: string | null;
  tiempo_asn_dias: number | null;
  priority: string;
  dias: number | null;
  dias_tipo: string | null;
  highlight_priority: "urgent" | "p1" | "pending" | "validate";
  goods_kind: "asn" | "return";
  expected_today: boolean;
};

export type ReceivingBoard = {
  measured_on: string;
  timezone: string;
  cards: ReceivingCard[];
  rows: ReceivingRow[];
};

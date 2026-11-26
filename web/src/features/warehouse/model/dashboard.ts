export type StatusSlice = {
  status_key: string;
  label: string;
  asn_count: number;
  tone: "y" | "pos" | "neg" | "info" | "warn" | "compare";
};

export type DockHour = {
  hour: number;
  expected: number;
  booked: number;
};

export type DashboardTableRow = {
  asn_id: number;
  client_short_name: string | null;
  priority: string;
  status_name: string;
  waiting_days: number | null;
};

export type ReceivingDashboard = {
  measured_on: string;
  timezone: string;
  open_receipts: number;
  open_lines: number;
  urgent: number;
  returns: number;
  return_purchase_orders: number;
  expected_today: number;
  expected_units: string;
  asn_count: number;
  statuses: StatusSlice[];
  hours: DockHour[];
  waiting: DashboardTableRow[];
  putaway: DashboardTableRow[];
};

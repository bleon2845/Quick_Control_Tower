export type SummaryDelta = {
  pctChange: number | null;
  direction: "up" | "down" | "flat";
  sentiment: "positive" | "negative" | "neutral";
  comparisonLabel: string;
  priorValue?: number | null;
  valueKind?: "count" | "percent" | "decimal";
  unit?: string | null;
};

export type KpiSummary = {
  total_orders?: number;
  on_time_orders?: number;
  late_orders?: number;
  on_time_pct?: number;
  late_pct?: number;
  onTimeStatus?: "positive" | "warning" | "negative" | null;
  onTimeNetStatus?: "positive" | "warning" | "negative" | null;
  inFullStatus?: "positive" | "warning" | "negative" | null;
  inFullNetStatus?: "positive" | "warning" | "negative" | null;
  lateStatus?: "positive" | "warning" | "negative" | null;
  lateNetStatus?: "positive" | "warning" | "negative" | null;
  quantity_expected?: number;
  quantity_received?: number;
  quantity_received_pct?: number;
  quantityReceivedStatus?: "positive" | "warning" | "negative" | null;
  quantity_pending?: number;
  total_lines?: number;
  cutoff_on_time_orders?: number;
  cutoff_late_orders?: number;
  cutoff_on_time_pct?: number;
  cutoff_late_pct?: number;
  in_full_orders?: number;
  in_full_issue_orders?: number;
  in_full_pct?: number;
  on_time_net_orders?: number;
  on_time_net_pct?: number;
  late_net_orders?: number;
  late_net_pct?: number;
  on_time_customer_excused?: number;
  in_full_net_orders?: number;
  in_full_net_issue_orders?: number;
  in_full_net_pct?: number;
  avg_lines_per_order?: number;
  total_quantity?: number;
  avg_quantity_per_order?: number;
};

export type ProcessMetric = {
  avg_days?: number;
  avg_hours?: number;
  median_days?: number;
  median_hours?: number;
};

export type InboundTabData = {
  summary: KpiSummary;
  summaryDeltas?: Partial<Record<keyof KpiSummary, SummaryDelta>>;
  charts: {
    expectedReceived: Array<{
      label: string;
      expected: number;
      received: number;
      expectedTrend: number;
      receivedTrend: number;
    }>;
    ordersOnTime: Array<{
      label: string;
      totalOrders: number;
      onTimeOrders: number;
      lateOrders: number;
      onTimePct: number;
      ordersTrend: number;
      onTimePctTrend: number;
    }>;
  };
  lateAsns?: Record<string, unknown>[];
  topProducts?: Record<string, unknown>[];
};

export type InboundDashboard = {
  empty?: boolean;
  error?: string;
  message?: string;
  meta?: KpiMeta;
  filters?: KpiFilters;
  summary?: KpiSummary;
  summaryByType?: { NORMAL: KpiSummary; RETURN: KpiSummary };
  tabKey?: "total" | "normal" | "return";
  tab?: InboundTabData;
  detailTableMeta?: { totalRows: number };
  measurementHelp?: Array<{ title: string; body: string }> | { title: string; body: string } | null;
  lateAsnsMeta?: { totalRows: number };
  topProductsMeta?: { totalRows: number };
  cached?: boolean;
};

export type OutboundDashboard = {
  empty?: boolean;
  error?: string;
  message?: string;
  meta?: KpiMeta;
  filters?: KpiFilters;
  summary?: KpiSummary;
  summaryDeltas?: Partial<Record<keyof KpiSummary, SummaryDelta>>;
  processMetrics?: Record<string, ProcessMetric>;
  measurementHelp?: Array<{ title: string; body: string }>;
  monthlyDespatched?: Array<{
    label: string;
    totalOrders: number;
    onTimeOrders: number;
    lateOrders: number;
    onTimePct: number;
    onTimePctTrend?: number;
  }>;
  volumeTrends?: {
    units: Array<{ label: string; value: number; highlight: boolean }>;
    orders: Array<{ label: string; value: number; highlight: boolean }>;
    lines: Array<{ label: string; value: number; highlight: boolean }>;
  };
  volumePallets?: {
    monthly: Array<{ label: string; value: number; highlight: boolean }>;
    daily: Array<{ label: string; value: number; highlight: boolean }>;
  };
  channelPie?: Array<{ name: string; value: number; percent: number }>;
  weekday?: {
    created: Array<{ day: string; orders: number }>;
    despatched: Array<{ day: string; orders: number }>;
  };
  top10Clients?: Array<{ name: string; orders: number; items: number }>;
  inFull?: OutboundInFullAnalysis;
  lateOnTimeOrders?: Record<string, unknown>[];
  lateCutoffOrders?: Record<string, unknown>[];
  detailTableMeta?: { totalRows: number };
  lateOnTimeMeta?: { totalRows: number };
  lateCutoffMeta?: { totalRows: number };
  cached?: boolean;
};

export type KpiDetailPage = {
  rows: Record<string, unknown>[];
  totalRows: number;
  page: number;
  pageSize: number;
  totalPages: number;
  error?: string;
};

export type InFullShareRow = {
  name: string;
  orders: number;
  pct: number;
};

export type InFullFamilyCard = {
  orders: number;
  pct: number;
  totalOrders: number;
};

export type InFullMonthlyPoint = {
  label: string;
  issueOrders: number;
  filteredIssueOrders?: number;
  approvedOrders?: number;
  deniedOrders?: number;
  pendingOrders?: number;
  inFullOrders: number;
  inFullPct: number;
  totalOrders: number;
};

export type OutboundInFullAnalysis = {
  shortage: InFullFamilyCard;
  overage: InFullFamilyCard;
  deltas: {
    shortage_pct?: SummaryDelta;
    overage_pct?: SummaryDelta;
  };
  monthly: InFullMonthlyPoint[];
  shareByType: InFullShareRow[];
  shareByResponsible: InFullShareRow[];
  shareByStatus: InFullShareRow[];
  filterOptions: {
    types: string[];
    responsibles: string[];
    statuses: string[];
  };
  totalRows: number;
  rows: Array<Record<string, unknown>>;
  yearRows?: Array<Record<string, unknown>>;
  empty?: boolean;
  error?: string;
};

export type InFullSectionFilters = {
  type: string;
  responsible: string;
  status: string;
};

export type KpiLastSync = {
  finishedAt: string | null;
  rowsUpserted: number;
  status: string;
};

export type KpiMeta = {
  refreshToken: string;
  clients: string[];
  canSelectDataSource: boolean;
  defaultDataSource: "postgresql" | "api";
  lastSync?: KpiLastSync | null;
};

export type KpiFilters = {
  year: string;
  month: string;
  period: string;
  client: string;
  dataSource: "postgresql" | "api";
};

export type KpiFilterState = KpiFilters;

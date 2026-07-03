export type FreqCode = "D" | "W" | "M" | "Y";

export type BlockFilters = {
  year: string;
  month: string;
  day: string;
  freq: FreqCode;
};

export type CommercialFilterState = {
  open: BlockFilters;
  closed: BlockFilters;
};

export type CommercialTableKey =
  | "priority_work"
  | "business_line_open"
  | "business_line_closed"
  | "won_accounts"
  | "lost_accounts"
  | "open_detail"
  | "closed_detail";

export type CommercialTableMeta = { totalRows: number };

export type CommercialOwnerShare = {
  name: string;
  pct: number;
};

export type CommercialFunnelCard = {
  stage: string;
  count: number;
  pctOfPool: number;
  amountInStage: number;
  pctAmountOfPool: number;
  owners: CommercialOwnerShare[];
  ownersAmount: CommercialOwnerShare[];
};

export type CommercialRankingRow = {
  rank: number;
  ownerName: string;
  totalAmount: number;
  dealCount: number;
};

export type CommercialDealsCreatedChart = {
  periods: string[];
  totalDeals: number[];
  series: { name: string; data: number[]; color: string }[];
};

export type CommercialMeta = {
  years: string[];
  months: string[];
  days: string[];
  freqOptions: { value: FreqCode; label: string }[];
  defaultFilters: CommercialFilterState;
  dataStatus: {
    databaseConfigured?: boolean;
    rowCount?: number;
    message?: string;
  };
  refreshToken?: string;
};

export type CommercialDashboard = {
  empty?: boolean;
  error?: string;
  message?: string;
  openFunnelCards?: CommercialFunnelCard[];
  openRanking?: CommercialRankingRow[];
  openDealCount?: number;
  openFunnelDealCount?: number;
  closedFunnelCards?: CommercialFunnelCard[];
  closedRanking?: CommercialRankingRow[];
  closedDealCount?: number;
  closedPoolDealCount?: number;
  closedPoolWarning?: boolean;
  openDealsCreated?: CommercialDealsCreatedChart;
  closedDealsCreated?: CommercialDealsCreatedChart;
  priorityWorkMeta?: CommercialTableMeta;
  businessLineOpenMeta?: CommercialTableMeta;
  businessLineClosedMeta?: CommercialTableMeta;
  wonAccountsMeta?: CommercialTableMeta;
  lostAccountsMeta?: CommercialTableMeta;
  openDetailMeta?: CommercialTableMeta;
  closedDetailMeta?: CommercialTableMeta;
  cached?: boolean;
};

export type CommercialTablePage = {
  columns: string[];
  rows: Record<string, string>[];
  totalRows: number;
  page: number;
  pageSize: number;
  heatmap?: boolean;
};

export type CommercialZone = "summary" | "charts" | "tables_meta";

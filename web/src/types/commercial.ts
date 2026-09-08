export type FreqCode = "D" | "W" | "M" | "Y";

export type BlockFilters = {
  year: string;
  month: string;
  day: string;
  freq: FreqCode;
  /** Solo open deals: probabilidad de ganancia (%). ``Todos`` = sin filtro. */
  probability?: string;
};

export type CommercialFilterState = {
  open: BlockFilters;
  closed: BlockFilters;
  /** Solo chart Deals by Win Probability (D/W/M). */
  prospectingFreq?: FreqCode;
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
  /** Transiciones hacia este bucket/cierre desde el último sync ETL. */
  syncDelta?: number;
};

export type CommercialProspectingChart = {
  periods: string[];
  series: { name: string; data: number[]; color: string }[];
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
  probabilityOptions?: string[];
  freqOptions: { value: FreqCode; label: string }[];
  defaultFilters: CommercialFilterState;
  dataStatus: {
    databaseConfigured?: boolean;
    rowCount?: number;
    message?: string;
  };
  refreshToken?: string;
  lastSync?: {
    finishedAt: string | null;
    rowsUpserted: number;
    status: string;
  } | null;
};

export type CommercialSummaryDeals = {
  dealCount: number;
  totalAmount: number;
  avgWonDays: number | null;
};

export type CommercialDashboard = {
  empty?: boolean;
  error?: string;
  message?: string;
  summaryDeals?: CommercialSummaryDeals;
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
  prospectingCards?: CommercialFunnelCard[];
  prospectingByDate?: CommercialProspectingChart;
  prospectingSyncSince?: string | null;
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

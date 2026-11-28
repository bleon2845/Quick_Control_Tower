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
  /** Deals asignados (cara conteo — Business Prospecting). */
  count?: number;
  /** Amount asignado (cara valor — Business Prospecting). */
  amount?: number;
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
  /** Won deals created in the same periods (for % Won). */
  wonDeals?: number[];
  /** Monthly team target (default 80). */
  target?: number;
  /** Per-commercial monthly target (default 20). */
  targetPerOwner?: number;
  /** % compliance vs team target for each period. Sigue siendo el del equipo. */
  compliancePct?: number[];
  /** Team Compliance: deals del equipo contra la meta del equipo. */
  teamCompliancePct?: Array<number | null>;
  /** Avg. Rep Compliance: promedio de los comerciales contra su meta. */
  avgRepCompliancePct?: Array<number | null>;
  /** Won / created % for each period. */
  wonPct?: number[];
  series: { name: string; data: number[]; color: string }[];
};

export type CommercialMonthlyManagementOwner = {
  name: string;
  created: number[];
  closed: number[];
  createdTotal: number;
  closedTotal: number;
  /** % Won del año. El de cada mes viaja en wonPct. */
  conversionPct: number;
  wonPct?: number[];
  annualWonPct?: number | null;
};

export type CommercialMonthlyManagementChart = {
  periods: string[];
  periodLabels: string[];
  targetPerOwner: number;
  owners: CommercialMonthlyManagementOwner[];
};

export type CommercialPriorityWorkRow = {
  id: string;
  account: string;
  commercial: string;
  amount: number;
  businessLine: string;
  daysOpen: number;
  probabilityPct: number | null;
  stage: string;
  created: string;
  /** high ≥ 90, mid ≥ 75, low ≥ 50. La pantalla solo traduce el nombre a un token. */
  probabilityStatus: "high" | "mid" | "low" | null;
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

export type CommercialWonVsInvoicedRow = {
  dealYear: number;
  dealMonth: number;
  clientName: string;
  commercial: string;
  crmAmount: number;
  invoicedAmount: number;
  pctVsProjected: number | null;
  highlightNotInvoiced: boolean;
};

export type CommercialPipelineRow = {
  ownerName: string;
  openDeals: number;
  openAmount: number;
  wonDeals: number;
  wonAmount: number;
  lostDeals: number;
  lostAmount: number;
  totalDeals: number;
  totalAmount: number;
  /** Alias: won deals (compat). */
  closedDeals: number;
  /** Alias: won amount (compat). */
  closedAmount: number;
  /** % Amount = wonAmount / totalAmount. */
  conversionPct: number;
  /** % Deals = wonDeals / totalDeals. */
  dealsConversionPct: number;
  /** Average days from create to win. */
  avgDaysWon: number | null;
  pipelineTotal: number;
  rankCreated: number;
  rankWon: number;
};

export type CommercialPipelineTotals = {
  openDeals: number;
  openAmount: number;
  wonDeals: number;
  wonAmount: number;
  lostDeals: number;
  lostAmount: number;
  totalDeals: number;
  totalAmount: number;
  /** Alias: won deals. */
  closedDeals: number;
  /** Alias: won amount. */
  closedAmount: number;
  /** Alias: total amount (open + won + lost). */
  pipelineAmount: number;
  conversionPct: number;
};

export type CommercialPipelineByCommercial = {
  rows: CommercialPipelineRow[];
  totals: CommercialPipelineTotals;
};

export type CommercialActivityCards = {
  activityVolume: number;
  accountsTouched: number;
  openFollowUps: number;
  staleAccounts: number;
  emailCount: number;
  callCount: number;
  eventCount: number;
  otherCount: number;
};

export type CommercialActivityByOwner = {
  rank: number;
  ownerName: string;
  activityCount: number;
  accountsTouched: number;
  emailCount: number;
  callCount: number;
  eventCount: number;
  openFollowUps: number;
};

export type CommercialActivityStaleAccount = {
  accountName: string;
  ownerName: string;
  lastActivity: string | null;
  daysSinceLast: number | null;
  activityCount: number;
  openFollowUps: number;
};

export type CommercialActivityPayload = {
  cards: CommercialActivityCards;
  byOwner: CommercialActivityByOwner[];
  staleAccounts: CommercialActivityStaleAccount[];
  staleDays: number;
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
  pipelineByCommercial?: CommercialPipelineByCommercial;
  commercialActivity?: CommercialActivityPayload;
  openDealsCreated?: CommercialDealsCreatedChart;
  closedDealsCreated?: CommercialDealsCreatedChart;
  monthlyManagement?: CommercialMonthlyManagementChart;
  prospectingCards?: CommercialFunnelCard[];
  prospectingByDate?: CommercialProspectingChart;
  prospectingSyncSince?: string | null;
  wonVsInvoiced?: CommercialWonVsInvoicedRow[];
  priorityWorkMeta?: CommercialTableMeta;
  businessLineOpenMeta?: CommercialTableMeta;
  businessLineClosedMeta?: CommercialTableMeta;
  wonAccountsMeta?: CommercialTableMeta;
  lostAccountsMeta?: CommercialTableMeta;
  openDetailMeta?: CommercialTableMeta;
  closedDetailMeta?: CommercialTableMeta;
  cached?: boolean;
};

export type CommercialBusinessLineHeatmap = {
  owners: string[];
  businessLines: string[];
  counts: number[][];
  amounts: number[][];
};

export type CommercialTablePage = {
  columns: string[];
  rows: Record<string, string>[];
  probabilityStatus?: Array<"high" | "mid" | "low" | null>;
  totalRows: number;
  page: number;
  pageSize: number;
  heatmap?: boolean;
  heatmapMatrix?: CommercialBusinessLineHeatmap;
};

export type CommercialZone = "summary" | "charts" | "tables_meta";

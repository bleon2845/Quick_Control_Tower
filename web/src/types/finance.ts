export type FinancePeriod = {
  year: number;
  month: number;
  label: string;
};

export type FinanceFilterState = {
  year: number;
  month: number;
  businessLine: string;
  bdm: string;
  customer: string;
  warehouseClient?: string;
};

export type FinanceTableKey =
  | "quotes"
  | "customers"
  | "commercial_ytd"
  | "newcustomer_ytd"
  | "newcustomer_detail"
  | "pending_review"
  | "mom_customers"
  | "inactive_customers"
  | "missing_bdm"
  | "negative_income"
  | "warehouse_asn_pallets"
  | "warehouse_storage_locations"
  | "warehouse_outbound_orders";

export type FinanceTableMeta = { totalRows: number };

export type FinanceGrowthStatus = "positive" | "negative" | "neutral";

export type FinanceComplianceStatus = "positive" | "warning" | "negative";

export type FinanceComplianceRank = "best" | "worst";

export type FinanceVariationStatus = "positive" | "negative";

export type FinanceYtdBlCard = {
  bl: string;
  amount: number;
  sharePct: number;
  avgGrowthPct: number | null;
  avgGrowthStatus?: FinanceGrowthStatus | null;
  budgetCompliancePct?: number | null;
  budgetComplianceStatus?: FinanceComplianceStatus | null;
  complianceRank?: FinanceComplianceRank | null;
  accentColor: string;
};

export type FinanceBdmCard = {
  label: string;
  amount: number;
  avgMonthly?: number;
  avgGrowthPct?: number | null;
  avgGrowthStatus?: FinanceGrowthStatus | null;
  newCustomersCount?: number;
  avgMonthlyAmount?: number;
  accentColor: string;
};

export type FinanceCompliance = {
  totalBudget: number;
  totalInvoiced: number;
  totalInProgress: number;
  totalExecuted: number;
  closingForecast: number;
  complianceForecastPct: number;
  monthClosed?: boolean;
};

export type FinanceComplianceGauges = {
  workDays: number;
  cutoffDays: number;
  remainingWorkDays: number;
  pctExecution: number;
};

export type FinanceMetricCard = {
  label: string;
  value: string;
  accentColor: string;
  subtitle?: string;
};

export type FinanceGroupedBarChart = {
  months: string[];
  series: {
    name: string;
    data: number[];
    color: string;
    customerCounts?: number[];
  }[];
};

export type FinanceMeta = {
  periods: FinancePeriod[];
  defaultPeriod: FinancePeriod | null;
  businessLines: string[];
  dataStatus: string;
  warehouseDataStatus?: string;
  closedMonths?: { year: number; month: number }[];
};

export type WarehouseSkuLocationAlert = {
  client: string;
  warehouse: string;
  location: string;
  type: string;
  skuCount: number;
};

export type FinanceDashboard = {
  year?: number;
  month?: number;
  periodLabel?: string;
  ytdBlCards?: FinanceYtdBlCard[];
  ytdTotal?: {
    amount: number;
    avgGrowthPct: number | null;
    avgGrowthStatus?: FinanceGrowthStatus | null;
    budgetCompliancePct?: number | null;
    budgetComplianceStatus?: FinanceComplianceStatus | null;
  } | null;
  compliance?: FinanceCompliance | null;
  complianceGauges?: FinanceComplianceGauges | null;
  complianceBlTable?: {
    columns: string[];
    rows: Record<string, string>[];
    growthStatus?: Array<Record<string, FinanceGrowthStatus | null>>;
    complianceStatus?: Array<Record<string, FinanceComplianceStatus | null>>;
  };
  quotesCards?: FinanceMetricCard[];
  customerCards?: FinanceMetricCard[];
  commercialBdmCards?: FinanceBdmCard[];
  newCustomerBdmCards?: FinanceBdmCard[];
  ytdMonthlyTotal?: {
    months: string[];
    invoiced: number[];
    compliancePct: (number | null)[];
    trend: (number | null)[];
    forecast: (number | null)[];
  };
  ytdBlHeatmap?: {
    blLabels: string[];
    months: string[];
    values: number[][];
    /** Budget compliance % per BL/month (pct_execution from QuickBooks analytics). */
    pctValues?: (number | null)[][];
    complianceStatus?: (FinanceComplianceStatus | null)[][];
    /** Distinct invoiced customers per BL/month. */
    customerCounts?: number[][];
    /** Average invoiced revenue per customer (amount / count). */
    avgRevenue?: (number | null)[][];
  };
  customerBlHeatmap?: {
    blLabels: string[];
    months: string[];
    values: number[][];
    growthPctValues?: (number | null)[][];
    growthStatusValues?: (FinanceGrowthStatus | null)[][];
  };
  ytdExecutedTable?: {
    columns: string[];
    rows: Record<string, string>[];
    growthStatus?: Array<Record<string, FinanceGrowthStatus | null>>;
    complianceStatus?: Array<Record<string, FinanceComplianceStatus | null>>;
  };
  quotesWonHistory?: {
    periods: string[];
    quoteCount: number[];
    invoiceValue: number[];
    trend?: (number | null)[];
  };
  commercialYtdGrouped?: FinanceGroupedBarChart;
  newCustomerYtdGrouped?: FinanceGroupedBarChart;
  warehouseBilling?: {
    visible: boolean;
    phase: string;
    client: string;
    clients?: string[];
    phaseNote: string;
    tariffLoaded: boolean;
    skuLocationAlerts?: WarehouseSkuLocationAlert[];
    month: {
      pallets: number;
      billed: number;
      asnLines: number;
      missingSkuCount: number;
      fee: number | null;
      receivingPallets?: number;
      receivingBilled?: number;
      receivingFee?: number | null;
      storagePallets?: number;
      storageBilled?: number;
      locationLines?: number;
      storageMissingSkuCount?: number;
      storageFee?: number | null;
      storageCapturedAt?: string | null;
      outboundPallets?: number;
      outboundBilled?: number;
      orderLines?: number;
      outboundMissingParcelCount?: number;
      outboundFee?: number | null;
      asnRows?: number;
      storageRows?: number;
      outboundRows?: number;
      receivingChangePct?: number | null;
      storageChangePct?: number | null;
      outboundChangePct?: number | null;
      receivingChangeStatus?: FinanceVariationStatus | null;
      storageChangeStatus?: FinanceVariationStatus | null;
      outboundChangeStatus?: FinanceVariationStatus | null;
      receivingTrend?: number[];
      storageTrend?: number[];
      outboundTrend?: number[];
      receivingSparkline?: number[];
      storageSparkline?: number[];
      outboundSparkline?: number[];
    };
    ytdMonthly: {
      months: string[];
      billed: number[];
      pallets: number[];
      receivingBilled?: number[];
      storageBilled?: number[];
      outboundBilled?: number[];
      receivingPallets?: number[];
      storagePallets?: number[];
      outboundPallets?: number[];
    };
  };
  quotesMeta?: FinanceTableMeta;
  customersMeta?: FinanceTableMeta;
  commercialYtdMeta?: FinanceTableMeta;
  newCustomerYtdMeta?: FinanceTableMeta;
  newCustomerDetailMeta?: FinanceTableMeta;
  pendingReviewMeta?: FinanceTableMeta;
  momCustomersMeta?: FinanceTableMeta;
  inactiveCustomersMeta?: FinanceTableMeta;
  missingBdmMeta?: FinanceTableMeta;
  negativeIncomeMeta?: FinanceTableMeta;
  alertCount?: number;
  warehouseAsnPalletsMeta?: FinanceTableMeta;
  warehouseStorageLocationsMeta?: FinanceTableMeta;
  warehouseOutboundOrdersMeta?: FinanceTableMeta;
  meta?: FinanceMeta;
  empty?: boolean;
  message?: string;
  error?: string;
  cached?: boolean;
};

export type FinanceTablePage = {
  columns: string[];
  rows: Record<string, string>[];
  growthStatus?: Array<Record<string, FinanceGrowthStatus | null>>;
  complianceStatus?: Array<Record<string, FinanceComplianceStatus | null>>;
  totalRows: number;
  page: number;
  pageSize: number;
  table?: FinanceTableKey;
};

export type FinanceUploadStatus = {
  blueJay: { loaded: boolean; rows: number };
  quickLogistics: { loaded: boolean; rows: number };
  primus: { loaded: boolean; rows: number };
  budgetPending: { loaded: boolean; rows: number };
  customerPending: { loaded: boolean; rows: number };
  newcustomerPending: { loaded: boolean; rows: number };
  warehouseTariff?: { loaded: boolean; rows: number };
  sessionFilesReady: boolean;
  analysisInputsReady: boolean;
  dbSnapshotsReady: boolean;
  dbHasViewData: boolean;
  lastPipeline?: Record<string, unknown> | null;
  messages?: string[];
};

export type FinanceAnalysisResult = {
  ok: boolean;
  insertedQuickbooks: number;
  pipeline: Record<string, unknown>;
  log: string[];
  customerMissingCount: number;
};

export type FinanceAnalysisErrorDetail = {
  message: string;
  stepKey?: string;
  stepLabel?: string;
  hint?: string;
  diagnostics?: {
    issues?: string[];
    emptyPrecioTotal?: number;
    emptyBudgetRows?: number;
  };
  pipeline?: Record<string, unknown>;
};

export type FinanceZone = "summary" | "charts" | "tables_meta";

export type FinanceCustomerCatalogRow = {
  nameCustomer: string;
  bdm: string;
  assignedBdm: string;
  customerProfile: string;
  industry: string;
  originCountry: string;
  customerLanguage: string;
  region: string;
  createdAt: string | null;
  createdBy: string;
  updatedAt: string | null;
  updatedBy: string;
};

export type FinanceCustomerCatalogResponse = {
  rows: FinanceCustomerCatalogRow[];
  totalRows: number;
  filters: {
    customers: string[];
    bdms: string[];
    assignedBdms: string[];
  };
};

export type OutboundOrderRow = {
  id: string;
  client: string | null;
  orderId: number;
  orderNumber: string | null;
  orderDate: string | null;
  despatchDate: string | null;
  firstName: string | null;
  companyName: string | null;
  address: string | null;
  channel: string | null;
  orderStatus: string | null;
  pallets: number | null;
  sku: string | null;
  qty: number | null;
  status: string | null;
};

export type FinanceCustomerCatalogWrite = {
  nameCustomer: string;
  bdm: string;
  assignedBdm: string;
  customerProfile: string;
  industry: string;
  originCountry: string;
  customerLanguage: string;
  region: string;
  originalNameCustomer?: string;
};

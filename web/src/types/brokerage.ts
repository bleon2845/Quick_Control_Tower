export type BrokerageMode =
  | "ALL"
  | "LTL"
  | "FTL"
  | "DEDICATED"
  | "TRANSFER"
  | "DRAYAGE";

export const TRANSPORT_SERVICE_MODES: Exclude<BrokerageMode, "ALL">[] = [
  "LTL",
  "FTL",
  "DEDICATED",
  "TRANSFER",
  "DRAYAGE",
];

export type BrokerageTab =
  | "quotes"
  | "resumen"
  | "booking"
  | "transito"
  | "clientes"
  | "comercial";

export type BrokerageFilterState = {
  mode: BrokerageMode;
  comercial: string;
  client: string;
  /** Catalog BDM from customer_quickbooks matched to Primus client. */
  bdm: string;
  /** Catalog Assigned BDM from customer_quickbooks matched to Primus client. */
  assignedBdm: string;
  transitStatus: string;
  /** Calendar year for booked-date filter (default: current year). */
  year: number;
  /** Calendar month 1–12 for booked-date filter (default: current month). */
  month: number;
};

export type BrokerageMeta = {
  rowCount: number;
  comerciales: string[];
  clientes: string[];
  bdms?: string[];
  assignedBdms?: string[];
  lineas: string[];
  dateFrom: string | null;
  dateTo: string | null;
  /** Years present in booked dates (+ current year). */
  years: number[];
  /** ISO timestamp of latest analytics row update (ETL Last Sync). */
  lastSync: string | null;
  /** Quotes tab ETL sync timestamps (Primus cost quotes + QuickApp). */
  quotesLastSync?: {
    primus: string | null;
    quickApp: string | null;
  };
  defaultFilters: BrokerageFilterState;
  generatedAt: string;
};

export type BrokerageShipmentRow = {
  bolId: number | null;
  bolNumber: string | null;
  date: string | null;
  estPuDate: string | null;
  dueDate: string | null;
  daysPending: number;
  linea: string | null;
  comercial: string | null;
  thirdParty: string | null;
  lane: string | null;
  estado: string | null;
  etapa: string | null;
  billTo: number;
  cost: number | null;
  costSource: string | null;
  noCost: boolean;
  marginUsd: number | null;
  marginPct: number | null;
  carrier: string | null;
  month: string | null;
};

export type BrokerageFunnelRow = {
  etapa: string;
  linea: string;
  count: number;
  usd: number;
  /** Share of services in selection (0–1). */
  pct: number;
  /** Share of billed amount in selection (0–1). */
  pctAmount?: number;
  /** Services that entered this stage since the previous analytics sync. */
  newSinceSync?: number;
};

export type BrokerageSummary = {
  facturado: number;
  promedioMensual: number;
  margenPct: number;
  insight: string;
  pendientesBooking: number;
  masAntiguoDias: number;
  enTransito: number;
  cancelados: number;
  clientesActivos: number;
  top5Pct: number;
  funnel: BrokerageFunnelRow[];
  lastMonth: string | null;
  lastMonthUsd: number;
};

export type BrokerageMonthlyLineMetrics = {
  count: number;
  usd: number;
  profit?: number;
  profitPct?: number;
  revenueGrowth?: number | null;
  profitGrowth?: number | null;
  avgProfitService?: number;
  avgProfitServiceGrowth?: number | null;
};

export type BrokerageCharts = {
  monthlyServices: {
    months: string[];
    labels: string[];
    /** Transport lines shown in Monthly Services QTY (LTL…DRAYAGE). */
    lines?: string[];
    countsByLine?: Record<string, number[]>;
    usdByLine?: Record<string, number[]>;
    /** USD del modo pedido. ALL suma todas las líneas. */
    modeRevenue?: Array<number | null> | null;
    ltlCounts: number[];
    ftlCounts: number[];
    ltlUsd: number[];
    ftlUsd: number[];
    table: Array<{
      month: string;
      label: string;
      byLine?: Record<string, BrokerageMonthlyLineMetrics>;
      ltlCount: number;
      ltlUsd: number;
      ltlProfit?: number;
      ltlProfitPct?: number;
      ltlRevenueGrowth?: number | null;
      ltlProfitGrowth?: number | null;
      ltlAvgProfitService?: number;
      ltlAvgProfitServiceGrowth?: number | null;
      ftlCount: number;
      ftlUsd: number;
      ftlProfit?: number;
      ftlProfitPct?: number;
      ftlRevenueGrowth?: number | null;
      ftlProfitGrowth?: number | null;
      ftlAvgProfitService?: number;
      ftlAvgProfitServiceGrowth?: number | null;
      totalCount: number;
      totalUsd: number;
      revenue?: number;
      profit?: number;
      /** Profit / Revenue (0–1). */
      profitPct?: number;
      /** MoM revenue growth ratio (0–1), null if no prior month. */
      revenueGrowth?: number | null;
      /** MoM profit growth ratio (0–1), null if no prior month. */
      profitGrowth?: number | null;
    }>;
  };
  repTrend: {
    months: string[];
    labels: string[];
    series: Array<{ name: string; values: number[] }>;
  };
  newClientsByMonth: {
    months: string[];
    labels: string[];
    counts: number[];
  };
  usStateMap?: {
    states: Array<{
      state: string;
      code: string;
      count: number;
      revenue: number;
      profit: number;
    }>;
  };
  topLanes?: {
    rows: Array<{
      lane: string;
      count: number;
      revenue: number;
      profit: number;
      totalWeight: number;
      totalPieces: number;
      profitOrder: number;
      profitWeight: number;
      profitPieces: number;
      /** Profit / Revenue (0–1). */
      profitPct: number;
    }>;
  };
};

export type BrokerageTables = {
  booking: {
    count: number;
    usdRisk: number;
    utilidadPotencial: number;
    rows: BrokerageShipmentRow[];
    growthStatus?: Array<Record<string, TransportVariationStatus | null>>;
  };
  transit: {
    statusFilters: Array<{ status: string; count: number; usd: number }>;
    totalCount: number;
    totalUsd: number;
    rows: BrokerageShipmentRow[];
    growthStatus?: Array<Record<string, TransportVariationStatus | null>>;
  };
  clients: {
    count: number;
    top5Pct: number;
    top10Pct: number;
    ranking: Array<{
      client: string;
      linea: string;
      comercial: string;
      count: number;
      usd: number;
      pct: number;
      cumPct: number;
    }>;
    growthStatus?: Array<Record<string, TransportVariationStatus | null>>;
    detail: {
      client: string;
      usd: number;
      count: number;
      margenPct: number;
      comercialPrincipal: string;
      antiguedad: string | null;
      cumulative: Array<{ month: string; usd: number }>;
      byLinea: Array<{ linea: string; count: number; usd: number; margenPct: number }>;
      growthStatus?: Array<Record<string, TransportVariationStatus | null>>;
    } | null;
  };
  ranking: {
    reps: Array<{
      comercial: string;
      linea: string;
      count: number;
      usd: number;
      margenUsd: number;
      margenPct: number;
      ticketProm: number;
    }>;
    newClients: Array<{
      client: string;
      linea: string | null;
      comercial: string | null;
      firstDate: string | null;
      usd: number;
    }>;
    growthStatus?: Array<Record<string, TransportVariationStatus | null>>;
    newClientsGrowthStatus?: Array<Record<string, TransportVariationStatus | null>>;
    lastMonthWithData: string | null;
  };
  quotes?: {
    rows: Array<{
      quoteDate: string | null;
      quoteNumber: string | null;
      costQuoteId: number | null;
      customerQuoteId: number | null;
      originZip: string | null;
      destinationZip: string | null;
      pieces: string | null;
      weight: number | null;
      uom: string | null;
      vendor: string | null;
      scac: string | null;
      quoteTotal: number | null;
      line: string | null;
      salesRep: string | null;
      booked: boolean;
      bolNumbers: string | null;
    }>;
    quoted: number;
    booked: number;
    year: number;
    month: number;
  };
};

export type BrokerageDashboard = {
  summary?: BrokerageSummary;
  charts?: BrokerageCharts;
  tables?: BrokerageTables;
};

export type BrokerageZone = "summary" | "charts" | "tables";

/** Transport Summary panel (`GET /api/brokerage/summary-panel`): Primus + QuickApp by line. */
export type TransportSummaryLine = "LTL" | "FTL" | "DEDICATED" | "TRANSFER" | "DRAYAGE";

export type TransportVariationStatus = "positive" | "negative" | "neutral";
export type TransportSummaryStageKey = "pending" | "transit" | "delivered" | "invoiced" | "canceled";

export type TransportSummaryTotals = {
  invoiced: number;
  services: number;
  avgAmount: number | null;
  gpUsd: number | null;
  gpPct: number | null;
};

export type TransportSummaryStageNote = {
  kind: "oldestDays" | "newSinceSync" | "avgDays" | "toBeInvoiced";
  value: number;
};

export type TransportSummaryStageCard = {
  line: TransportSummaryLine;
  source: "Primus" | "QuickApp";
  openAmount: number;
  openCount: number;
  waitingOverDays: number;
  waitingCount: number;
  stages: Array<{
    stage: TransportSummaryStageKey;
    label: string;
    count: number;
    amount: number;
    note: TransportSummaryStageNote | null;
  }>;
};

export type TransportSummaryLineRow = {
  line: TransportSummaryLine;
  source: "Primus" | "QuickApp";
  invoiced: number;
  share: number;
  shareStatus?: "positive" | "neutral" | "negative" | null;
  services: number;
  avgMonthly: number;
  avgAmount: number | null;
  gpUsd: number | null;
  gpPct: number | null;
  gpStatus?: "positive" | "negative" | null;
  hasCost: boolean;
  monthGrowth: number | null;
  monthGrowthStatus?: TransportVariationStatus | null;
  daily: {
    current: number[];
    previous: number[];
    total: number;
    previousSameDay: number;
    pace: number | null;
    paceStatus?: TransportVariationStatus | null;
  };
};

export type TransportSummaryTopRow = {
  name: string;
  invoiced: number;
  services: number;
  gpPct: number | null;
  gpStatus?: "positive" | "negative" | null;
};

export type TransportSummaryPanel = {
  period: {
    year: number;
    month: number;
    monthLabel: string;
    previousMonthLabel: string;
    ytdLabel: string;
    isCurrentMonth: boolean;
    dayCutoff: number;
  };
  overall: {
    invoiced: number;
    services: number;
    avgMonthly: number;
    avgAmount: number | null;
    gpPct: number | null;
    gpUsd: number | null;
    openPipeline: number;
    openServices: number;
    newSinceSync: number;
    /** New open minus closed/canceled since last sync (▲ / = / ▼). */
    pipelineDeltaSinceSync: number;
    month: TransportSummaryTotals;
    previousMonth: TransportSummaryTotals;
    growth: {
      invoiced: number | null;
      services: number | null;
      avgMonthly: number | null;
      avgAmount: number | null;
      /** GP % change in points (0.016 = 1.6 pp). */
      gpPp: number | null;
    };
    growthStatus?: Partial<Record<"invoiced" | "services" | "avgMonthly" | "avgAmount" | "gpPp", TransportVariationStatus | null>>;
    /** YTD averages shown under the selected-month hero values. */
    yearAvg: {
      invoiced: number;
      services: number;
      avgAmount: number | null;
      gpPct: number | null;
    };
  };
  stages: TransportSummaryStageCard[];
  lines: {
    rows: TransportSummaryLineRow[];
    total: {
      invoiced: number;
      services: number;
      avgMonthly: number;
      avgAmount: number | null;
      gpUsd: number | null;
      gpPct: number | null;
      monthGrowth: number | null;
      monthGrowthStatus?: TransportVariationStatus | null;
      dailyTotal: number;
      dailyPace: number | null;
      dailyPaceStatus?: TransportVariationStatus | null;
    };
  };
  monthly: {
    labels: string[];
    revenue: number[];
    services: number[];
    gpPct: Array<number | null>;
    partialLast: boolean;
    trendRevenue?: Array<number | null> | null;
    trendServices?: Array<number | null> | null;
  };
  tops: {
    clients: TransportSummaryTopRow[];
    lanes: TransportSummaryTopRow[];
    bdms: TransportSummaryTopRow[];
    assignedBdms: TransportSummaryTopRow[];
  };
  /** Tops pre-aggregated for All + each service line (Top Performers filter). */
  topsByLine?: Record<
    "ALL" | TransportSummaryLine,
    {
      clients: TransportSummaryTopRow[];
      lanes: TransportSummaryTopRow[];
      bdms: TransportSummaryTopRow[];
      assignedBdms: TransportSummaryTopRow[];
    }
  >;
  monthOverMonth: {
    labels: string[];
    lines: Record<
      TransportSummaryLine,
      { revenue: number[]; gp: Array<number | null>; services: number[] }
    >;
    totals?: Partial<Record<"revenue" | "services" | "gp", Array<number | null>>>;
    variations?: Partial<Record<"revenue" | "services" | "gp", Array<number | null>>>;
    variationStatus?: Partial<Record<"revenue" | "services" | "gp", Array<TransportVariationStatus | null>>>;
    lineVariations?: Partial<
      Record<TransportSummaryLine, Partial<Record<"revenue" | "services" | "gp", Array<number | null>>>>
    >;
    lineVariationStatus?: Partial<
      Record<TransportSummaryLine, Partial<Record<"revenue" | "services" | "gp", Array<TransportVariationStatus | null>>>>
    >;
  };
  generatedAt: string;
};

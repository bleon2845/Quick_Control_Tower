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

export type BrokerageCharts = {
  monthlyServices: {
    months: string[];
    labels: string[];
    ltlCounts: number[];
    ftlCounts: number[];
    ltlUsd: number[];
    ftlUsd: number[];
    table: Array<{
      month: string;
      label: string;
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
  };
  transit: {
    statusFilters: Array<{ status: string; count: number; usd: number }>;
    totalCount: number;
    totalUsd: number;
    rows: BrokerageShipmentRow[];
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
    detail: {
      client: string;
      usd: number;
      count: number;
      margenPct: number;
      comercialPrincipal: string;
      antiguedad: string | null;
      cumulative: Array<{ month: string; usd: number }>;
      byLinea: Array<{ linea: string; count: number; usd: number; margenPct: number }>;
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

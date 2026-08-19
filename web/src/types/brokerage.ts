export type BrokerageMode = "ALL" | "LTL" | "FTL";

export type BrokerageTab =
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
};

export type BrokerageMeta = {
  rowCount: number;
  comerciales: string[];
  clientes: string[];
  lineas: string[];
  dateFrom: string | null;
  dateTo: string | null;
  /** ISO timestamp of latest analytics row update (ETL Last Sync). */
  lastSync: string | null;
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
  pct: number;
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
      ftlCount: number;
      ftlUsd: number;
      totalCount: number;
      totalUsd: number;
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
};

export type BrokerageDashboard = {
  summary?: BrokerageSummary;
  charts?: BrokerageCharts;
  tables?: BrokerageTables;
};

export type BrokerageZone = "summary" | "charts" | "tables";

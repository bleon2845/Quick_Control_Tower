export type OperationalOverviewAccent = "red" | "green" | "yellow";

export type OperationalOverviewSectionKey = "unprocessed" | "in_process" | "finished";

export type OperationalOverviewDeltaDirection = "up" | "down" | "flat";

export type OperationalOverviewSectionTotals = {
  key: OperationalOverviewSectionKey;
  orderCount: number;
  lineCount: number;
  unitCount: number;
  sharePct: number;
  deltaOrders: number | null;
  deltaSharePct: number | null;
  deltaDirection: OperationalOverviewDeltaDirection | null;
  newOrdersSinceLastSync: number | null;
};

export type OperationalOverviewOverview = {
  sections: OperationalOverviewSectionTotals[];
  previousSnapshotAt: string | null;
};

export type OperationalOverviewOrderArrivalSeries = {
  status: string;
  data: number[];
};

export type OperationalOverviewOrderArrivalHourly = {
  categories: string[];
  series: OperationalOverviewOrderArrivalSeries[];
};

export type OperationalOverviewOrderArrivalProfile = {
  availableDates: string[];
  byDate: OperationalOverviewOrderArrivalHourly;
  byHourByDate: Record<string, OperationalOverviewOrderArrivalHourly>;
};

export type OperationalOverviewPickingProfile = {
  date: string;
  availableDates: string[];
  byDate: OperationalOverviewOrderArrivalHourly;
  byHourByDate: Record<string, OperationalOverviewOrderArrivalHourly>;
};

export type OperationalOverviewSectionCharts = {
  pickingHourly?: OperationalOverviewPickingProfile;
  orderArrivalHourly?: OperationalOverviewOrderArrivalProfile;
};

export type OperationalOverviewPriorityTier = "red" | "yellow" | "green";

export type OperationalOverviewPriorityBreakdown = {
  priorityUrgent: number;
  priority1: number;
  priority2: number;
  priority3: number;
};

export type OperationalOverviewStatusCard = {
  status: string;
  orderCount: number;
  lineCount: number;
  itemQuantitySum: number;
  itemSkuSum: number;
  avgDurationLabel?: string | null;
  accent: OperationalOverviewAccent;
  priorityBreakdown: OperationalOverviewPriorityBreakdown;
};

export type OperationalOverviewOrderRow = {
  status: string;
  clientShortName: string | null;
  orderNumber: string | null;
  qtySku: number;
  qtyUnits: number;
  orderDate: string | null;
  requiredDeliveryDate: string | null;
  requiredDespatchDate: string | null;
  waitingTime: string | null;
  pickingTime?: string | null;
  pickingStartTime?: string | null;
  pickingFinishTime?: string | null;
  pickingUser?: string | null;
  packingTime?: string | null;
  despatchDate?: string | null;
  despatchUser?: string | null;
  priority: string | null;
  highlightWaitingTime: boolean;
  highlightPickingTime: boolean;
  highlightPriorityUrgent: boolean;
  highlightPriorityTier?: OperationalOverviewPriorityTier | null;
  highlightMissingPickingStart?: boolean;
  highlightMissingPickingFinish?: boolean;
};

export type OperationalOverviewSection = {
  key: OperationalOverviewSectionKey;
  title: string;
  statuses: string[];
  cards: OperationalOverviewStatusCard[];
  rows: OperationalOverviewOrderRow[];
  charts?: OperationalOverviewSectionCharts;
  invalidPicking?: {
    orderCount: number;
  };
  avgPickingPerOrder?: {
    label: string | null;
  };
};

export type OperationalOverviewDashboard = {
  sections: OperationalOverviewSection[];
  overview: OperationalOverviewOverview;
  clients: string[];
  selectedClient: string;
  totalOrders: number;
  lastSync: {
    finishedAt: string;
    rowsUpserted: number;
    status: string;
  } | null;
};

export type OperationalOverviewSummary = {
  cards: OperationalOverviewStatusCard[];
  totalOrders: number;
  lastSync: OperationalOverviewDashboard["lastSync"];
};

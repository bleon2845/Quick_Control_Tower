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
  highlightInvalidPickingUser?: boolean;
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

// --- Hour by hour view (/api/operational-overview/hourly) ---

export type OperationalHourlyStatusGroup = "unprocessed" | "in_process" | "ready_to_ship" | "finished";

export type OperationalHourlyHistoryPoint = { at: string; count: number };

export type OperationalHourlyStatus = {
  status: string;
  group: OperationalHourlyStatusGroup;
  count: number;
  previousCount: number | null;
  history: OperationalHourlyHistoryPoint[];
  avgHours: number | null;
  avgMetric: "waitingtime" | "pickingtime" | "packingtime" | null;
  mustShipToday: number;
};

export type OperationalHourlyRow = {
  hour: number;
  label: string;
  isCurrent: boolean;
  isFuture: boolean;
  arrived: number | null;
  arrivedLastWeek: number | null;
  pickingStarted: number | null;
  pickingFinished: number | null;
  despatched: number | null;
  packed: number | null;
  net: number | null;
  openOrders: number | null;
  inPicked: number | null;
  activePickers: number | null;
};

export type OperationalHourlyPicker = {
  user: string;
  state: "active" | "recent" | "idle";
  ordersToday: number;
  currentOrder: string | null;
  currentMinutes: number | null;
  lastActivityAt: string | null;
  idleMinutes: number | null;
  rank: number;
};

export type OperationalHourlyBoardStatus = {
  status: string;
  count: number;
  syncDelta: number | null;
};

export type OperationalHourlyBoardStage = {
  stage: "unprocessed" | "in_process" | "ready_to_ship";
  count: number;
  syncDelta: number | null;
  /** Longest time a Packed order in this cell has been ready, in minutes. */
  oldestPackedMinutes: number | null;
  statuses: OperationalHourlyBoardStatus[];
};

export type OperationalHourlyBoardTier = {
  key: string;
  count: number;
  shippedToday: number;
  stages: OperationalHourlyBoardStage[];
};

export type OperationalHourlyBoardClient = {
  client: string;
  openOrders: number;
  mustShipToday: number;
  mustShipNotStarted: number;
  mustShipNotStartedFlag?: boolean;
  mustShipSyncDelta?: number | null;
  mustShipStatuses?: OperationalHourlyBoardStatus[];
  tiers: OperationalHourlyBoardTier[];
};

export type OperationalHourlyBoardTotal = {
  tier: string;
  stage: string;
  count: number;
  syncDelta: number | null;
  statuses: OperationalHourlyBoardStatus[];
};

export type OperationalHourlyPriorityBoard = {
  previousCut: string | null;
  mustShipShippedToday: number;
  clients: OperationalHourlyBoardClient[];
  boardTotals?: {
    tiers: { key: string; count: number }[];
    cells: OperationalHourlyBoardTotal[];
  };
};

export type OperationalHourlyPeak = { label: string; value: number };

export type OperationalHourlyView = {
  date: string;
  asOf: string;
  currentHour: number;
  shift: { startHour: number; endHour: number };
  idleThresholdMinutes: number;
  totals: { arrivedToday: number; openOrders: number; despatchedToday: number };
  statusFlow: OperationalHourlyStatus[];
  cuts: string[];
  priority: {
    total: number;
    tiers: { key: string; count: number; statuses: { status: string; count: number }[] }[];
    mustShipToday: number;
    mustShipUnprocessed: number;
    mustShipInProcess: number;
    invalidPicking: number;
    mustShipInvalidPicking: number;
  };
  priorityBoard: OperationalHourlyPriorityBoard;
  hours: OperationalHourlyRow[];
  peaks?: {
    arrived: OperationalHourlyPeak | null;
    inPicked: OperationalHourlyPeak | null;
    despatched: OperationalHourlyPeak | null;
    pickingFinished: OperationalHourlyPeak | null;
    packed: OperationalHourlyPeak | null;
    open: OperationalHourlyPeak | null;
  };
  mostProductive: {
    hour: string;
    pickingFinished: number;
    pickers: number;
    perPicker: number | null;
    peakDespatchHour: string | null;
    peakDespatch: number;
    series: { label: string; value: number }[];
  } | null;
  bottleneck: {
    status: string;
    nextStatus: string;
    count: number;
    avgHours: number | null;
    growthToday: number | null;
    sinceLabel: string | null;
    history: OperationalHourlyHistoryPoint[];
  } | null;
  pickers: OperationalHourlyPicker[];
  selectedClient: string;
  lastSyncAt: string | null;
};

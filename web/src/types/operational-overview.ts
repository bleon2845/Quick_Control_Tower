export type OperationalOverviewAccent = "red" | "green" | "yellow";

export type OperationalOverviewSectionKey = "unprocessed" | "in_process" | "finished";

export type OperationalOverviewStatusCard = {
  status: string;
  orderCount: number;
  itemQuantitySum: number;
  itemSkuSum: number;
  avgDurationLabel?: string | null;
  accent: OperationalOverviewAccent;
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
  packingTime?: string | null;
  pickingStartTime?: string | null;
  pickingFinishTime?: string | null;
  pickingUser?: string | null;
  priority: string | null;
  highlightWaitingTime: boolean;
  highlightPickingTime: boolean;
  highlightPriorityUrgent: boolean;
};

export type OperationalOverviewSection = {
  key: OperationalOverviewSectionKey;
  title: string;
  statuses: string[];
  cards: OperationalOverviewStatusCard[];
  rows: OperationalOverviewOrderRow[];
};

export type OperationalOverviewDashboard = {
  sections: OperationalOverviewSection[];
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

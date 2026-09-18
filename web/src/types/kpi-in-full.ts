export type InFullSource = "excel" | "manual";

export type InFullNovedad = {
  orderNumber: string;
  sku: string;
  customer: string;
  reportDate: string | null;
  orderDate: string | null;
  despatchDate: string | null;
  resolutionDate: string | null;
  type: string;
  responsible: string;
  qty: number | null;
  cost: number | null;
  status: string;
  comments: string;
  source: InFullSource | string;
  createdAt: string | null;
  updatedAt: string | null;
  createdBy: string;
  updatedBy: string;
};

export type InFullNovedadPayload = {
  customer: string;
  reportDate: string | null;
  orderDate: string | null;
  resolutionDate: string | null;
  orderNumber: string;
  type: string;
  responsible: string;
  sku: string;
  qty: number | null;
  cost: number | null;
  status: string;
  comments: string;
};

export type InFullListResponse = {
  total: number;
  rows: InFullNovedad[];
};

export type InFullWriteResult = {
  inserted: number;
  updated: number;
  skipped?: number;
  rowCount?: number;
  errors?: Array<{ row: number; message: string }>;
};

export type InFullRowKey = {
  orderNumber: string;
  sku: string;
};

export type InFullDeleteResult = {
  deleted: number;
  rowCount?: number;
};

export type InFullBulkPatch = {
  keys: InFullRowKey[];
  customer?: string;
  reportDate?: string | null;
  orderDate?: string | null;
  resolutionDate?: string | null;
  type?: string;
  responsible?: string;
  qty?: number | null;
  cost?: number | null;
  status?: string;
  comments?: string;
};

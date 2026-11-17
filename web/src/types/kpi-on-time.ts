export type OnTimeStream = "outbound" | "inbound";

export type OnTimeNovedad = {
  stream: OnTimeStream | string;
  orderNumber: string;
  customer: string;
  reportDate: string | null;
  orderDate: string | null;
  eventDate: string | null;
  resolutionDate: string | null;
  type: string;
  responsible: string;
  status: string;
  comments: string;
  source: string;
  createdAt: string | null;
  updatedAt: string | null;
  createdBy: string;
  updatedBy: string;
};

export type OnTimeNovedadPayload = {
  customer: string;
  reportDate: string | null;
  resolutionDate: string | null;
  orderNumber: string;
  type: string;
  responsible: string;
  status: string;
  comments: string;
};

export type OnTimeListResponse = {
  total: number;
  rows: OnTimeNovedad[];
};

export type OnTimeWriteResult = {
  inserted: number;
  updated: number;
  skipped?: number;
  rowCount?: number;
  errors?: Array<{ row: number; message: string }>;
};

export type OnTimeDeleteResult = {
  deleted: number;
  rowCount?: number;
};

export type OnTimeBulkPatch = {
  keys: string[];
  customer?: string;
  reportDate?: string | null;
  resolutionDate?: string | null;
  type?: string;
  responsible?: string;
  status?: string;
  comments?: string;
};

export type ImportMailStatus = "processed" | "needs_review" | "failed";
export type ImportAsnStatus = "accepted" | "needs_review";

export type ImportDocumentsLastRun = {
  startedAt: string | null;
  finishedAt: string | null;
  status: string;
  found: number;
  processed: number;
  needsReview: number;
  failed: number;
  errorMessage: string | null;
  durationMs: number | null;
  triggeredBy: string | null;
};

export type ImportDocumentsSummary = {
  days: number;
  mails: { processed: number; needs_review: number; failed: number; total: number };
  successRate: number | null;
  failedSteps: Record<string, number>;
  asns: { accepted: number; needs_review: number; total: number };
  inputTokens: number;
  outputTokens: number;
  estimatedCostUsd: number | null;
  lastRun: ImportDocumentsLastRun | null;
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

export type InboundAsnRow = {
  id: number;
  client: string | null;
  status: string | null;
  warehouse: string | null;
  supplier: string | null;
  poReference: string | null;
  estimatedDelivery: string | null;
  comments: string | null;
  goodsInType: string | null;
  lines: number;
  goodsQty: number | null;
  qtyUnits: number | null;
  dateBooked: string | null;
  billOfLading: string | null;
  packageCount: number | null;
  packageType: string | null;
  containerSize: string | null;
};

export type ImportMail = {
  id: number;
  subject: string;
  sender: string | null;
  receivedAt: string | null;
  asnNumbers: string[];
  documents: string[];
  status: ImportMailStatus;
  failedStep: string | null;
  errorMessage: string | null;
  attempts: number;
  inputTokens: number;
  outputTokens: number;
  estimatedCostUsd: number | null;
  firstAttemptAt: string | null;
  lastAttemptAt: string | null;
};

export type ImportAsn = {
  asnNumber: string;
  mintsoftAsnIds: number[];
  client: string | null;
  containerSize: string | null;
  originPort: string | null;
  originCity: string | null;
  originCountry: string | null;
  destinationPort: string | null;
  destinationCity: string | null;
  destinationCountry: string | null;
  packageCount: number | null;
  packageType: string | null;
  reviewStatus: ImportAsnStatus;
  reviewReason: string | null;
  documentName: string | null;
  matchRule: string | null;
  confidence: number | null;
  mailSubject: string | null;
  mailReceivedAt: string | null;
  updatedAt: string | null;
};

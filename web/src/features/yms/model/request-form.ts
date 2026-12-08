/**
 * Lógica pura del asistente de solicitud YMS.
 * F2: insertar `{ key: "documents" }` en REQUEST_FORM_STEPS entre transport y notifications.
 */

import { shiftSiteDay } from "@/features/yms/model/format";
import type {
  AppointmentDirection,
  CreateAppointmentBody,
  MaterialType,
  ReceivingType,
  YmsReference,
} from "@/features/yms/model/types";

export const REF_TYPES = ["asn", "bl", "container", "po"] as const;
export type RefTypeId = (typeof REF_TYPES)[number];
export type RefType = RefTypeId | "";
export type RefRow = { type: RefType; value: string };

export const REF_LABELS: Record<RefTypeId, string> = {
  asn: "ASN",
  bl: "BOL",
  container: "CONTAINER",
  po: "PO",
};

/** Códigos estables de vehicle_type (lista cerrada). */
export const VEHICLE_TYPES = [
  { code: "dry_van_53", labelKey: "yms.form.vehicleTypes.dryVan53" },
  { code: "reefer", labelKey: "yms.form.vehicleTypes.reefer" },
  { code: "container_20", labelKey: "yms.form.vehicleTypes.container20" },
  { code: "container_40", labelKey: "yms.form.vehicleTypes.container40" },
  { code: "flatbed", labelKey: "yms.form.vehicleTypes.flatbed" },
  { code: "sprinter_van", labelKey: "yms.form.vehicleTypes.sprinterVan" },
] as const;

export type VehicleTypeCode = (typeof VEHICLE_TYPES)[number]["code"];

export function isVehicleTypeCode(value: string): value is VehicleTypeCode {
  return VEHICLE_TYPES.some((item) => item.code === value);
}

/** Etiqueta i18n si es un código conocido; si no, el texto crudo (dato viejo). */
export function vehicleTypeLabel(value: string | null | undefined, t: (key: string) => string): string {
  if (!value) return "";
  const match = VEHICLE_TYPES.find((item) => item.code === value);
  return match ? t(match.labelKey) : value;
}

/** Pasos del asistente. Documents se añade en F2 sin rehacer el contenedor. */
export type RequestStepKey = "schedule" | "cargo" | "transport" | "notifications" | "documents";

export type RequestStepDef = {
  key: Exclude<RequestStepKey, "documents"> | "documents";
};

export const REQUEST_FORM_STEPS: readonly RequestStepDef[] = [
  { key: "schedule" },
  { key: "cargo" },
  { key: "transport" },
  { key: "notifications" },
] as const;

export type WizardView = RequestStepKey | "review";

export type ReceivingValue = {
  receivingType: ReceivingType | "";
  materialType: MaterialType | "";
  quantity: string;
};

export type RequestFormDraft = {
  direction: AppointmentDirection;
  siteId: number | null;
  clientId: number | null;
  day: string | null;
  startAt: string | null;
  endAt: string | null;
  refs: Array<{ type: RefTypeId; value: string }>;
  draftRef: RefRow;
  receiving: ReceivingValue;
  emails: string[];
  carrier: string;
  vehicleType: string;
  container: string;
  plate: string;
  driverName: string;
  driverPhone: string;
  notes: string;
};

export type StepValidateContext = {
  isClient: boolean;
  requiredLabel: string;
  referenceRequiredLabel: string;
  quantityInvalidLabel: string;
};

export function isEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

export function emailKey(value: string): string {
  return value.trim().toLowerCase();
}

export function nextSevenSiteDays(today: string): string[] {
  return Array.from({ length: 7 }, (_, index) => shiftSiteDay(today, index));
}

export function durationMinutes(startAt: string, endAt: string): number {
  return Math.round((new Date(endAt).getTime() - new Date(startAt).getTime()) / 60_000);
}

/** "1 h 30 min" / "45 min" / "2 h". */
export function formatDurationText(totalMinutes: number): string {
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours > 0 && minutes > 0) return `${hours} h ${minutes} min`;
  if (hours > 0) return `${hours} h`;
  return `${minutes} min`;
}

export function stepQuantity(current: string, delta: number): string {
  const trimmed = current.trim();
  if (!trimmed) return delta > 0 ? "1" : "";
  const quantity = Number(trimmed);
  if (!Number.isInteger(quantity) || quantity <= 1) {
    return delta > 0 ? "1" : "";
  }
  const next = quantity + delta;
  return String(Math.max(1, next));
}

export function validateReferences(
  rows: RefRow[],
  requiredLabel: string,
): { references: YmsReference[]; error: string | null } {
  const errors: string[] = [];
  const references: YmsReference[] = [];
  for (const row of rows) {
    const value = row.value.trim();
    const hasType = Boolean(row.type);
    const hasValue = value.length > 0;
    if (!hasType && !hasValue) continue;
    if (!hasType || !hasValue) {
      errors.push(requiredLabel);
      continue;
    }
    references.push({ type: row.type, value });
  }
  if (references.length === 0) {
    return { references: [], error: requiredLabel };
  }
  if (errors.length) {
    return { references: [], error: requiredLabel };
  }
  return { references, error: null };
}

/** Al Continue: una fila completa se agrega; una a medias falla. */
export function commitDraftReference(
  refs: Array<{ type: RefTypeId; value: string }>,
  draft: RefRow,
  requiredLabel: string,
): {
  refs: Array<{ type: RefTypeId; value: string }>;
  draft: RefRow;
  error: string | null;
} {
  const value = draft.value.trim();
  const hasType = Boolean(draft.type);
  const hasValue = value.length > 0;
  if (!hasType && !hasValue) {
    return { refs, draft: { type: "", value: "" }, error: null };
  }
  if (!hasType || !hasValue) {
    return { refs, draft, error: requiredLabel };
  }
  return {
    refs: [...refs, { type: draft.type as RefTypeId, value }],
    draft: { type: "", value: "" },
    error: null,
  };
}

export function validateStep(
  step: RequestStepKey,
  draft: RequestFormDraft,
  ctx: StepValidateContext,
): Record<string, string> {
  const errors: Record<string, string> = {};
  if (step === "schedule") {
    if (!draft.siteId) errors.site = ctx.requiredLabel;
    if (!ctx.isClient && !draft.clientId) errors.client = ctx.requiredLabel;
    if (!draft.day) errors.day = ctx.requiredLabel;
    if (!draft.startAt) errors.start = ctx.requiredLabel;
    if (!draft.endAt) errors.end = ctx.requiredLabel;
    return errors;
  }
  if (step === "cargo") {
    const committed = commitDraftReference(draft.refs, draft.draftRef, ctx.referenceRequiredLabel);
    if (committed.error) errors.references = committed.error;
    else {
      const { error } = validateReferences(
        committed.refs.map((row) => ({ type: row.type, value: row.value })),
        ctx.referenceRequiredLabel,
      );
      if (error) errors.references = error;
    }
    if (!draft.receiving.receivingType) errors.receiving = ctx.requiredLabel;
    if (draft.receiving.receivingType === "normal") {
      if (!draft.receiving.materialType) errors.material = ctx.requiredLabel;
      const quantity = Number(draft.receiving.quantity);
      if (!/^\d+$/.test(draft.receiving.quantity.trim()) || quantity <= 0) {
        errors.quantity = ctx.quantityInvalidLabel;
      }
    }
    return errors;
  }
  // transport / notifications / documents: Continue no exige campos.
  return errors;
}

export function isStepFieldsComplete(
  step: RequestStepKey,
  draft: RequestFormDraft,
  ctx: Pick<StepValidateContext, "isClient">,
): boolean {
  if (step === "schedule") {
    return Boolean(
      draft.siteId &&
        (ctx.isClient || draft.clientId) &&
        draft.day &&
        draft.startAt &&
        draft.endAt,
    );
  }
  if (step === "cargo") {
    if (!draft.receiving.receivingType) return false;
    if (draft.refs.length === 0) return false;
    if (draft.receiving.receivingType === "normal") {
      const quantity = Number(draft.receiving.quantity);
      if (!draft.receiving.materialType) return false;
      if (!/^\d+$/.test(draft.receiving.quantity.trim()) || quantity <= 0) return false;
    }
    return true;
  }
  // transport / notifications se marcan completos al Continue.
  return false;
}

export function stepIndex(key: RequestStepKey): number {
  return REQUEST_FORM_STEPS.findIndex((step) => step.key === key);
}

export function nextStepKey(key: RequestStepKey): RequestStepKey | "review" {
  const index = stepIndex(key);
  if (index < 0 || index >= REQUEST_FORM_STEPS.length - 1) return "review";
  return REQUEST_FORM_STEPS[index + 1].key as RequestStepKey;
}

export function prevStepKey(key: RequestStepKey): RequestStepKey | null {
  const index = stepIndex(key);
  if (index <= 0) return null;
  return REQUEST_FORM_STEPS[index - 1].key as RequestStepKey;
}

export function buildCreateAppointmentBody(
  draft: RequestFormDraft,
  isClient: boolean,
): CreateAppointmentBody {
  const quantity = Number(draft.receiving.quantity);
  const isNormal = draft.receiving.receivingType === "normal";
  return {
    site_id: draft.siteId!,
    // Un cliente nunca envía client_id: el backend usa su alcance.
    client_id: isClient ? undefined : draft.clientId,
    direction: draft.direction,
    start_at: draft.startAt!,
    duration_minutes: durationMinutes(draft.startAt!, draft.endAt!),
    references: draft.refs.map((row) => ({ type: row.type, value: row.value })),
    notify_emails: draft.emails,
    notes: draft.notes.trim() || null,
    carrier: draft.carrier.trim() || null,
    vehicle_type: draft.vehicleType.trim() || null,
    container_or_trailer: draft.container.trim() || null,
    plate: draft.plate.trim() || null,
    driver_name: draft.driverName.trim() || null,
    driver_phone: draft.driverPhone.trim() || null,
    receiving_type: draft.receiving.receivingType as ReceivingType,
    material_type: isNormal ? (draft.receiving.materialType as MaterialType) : null,
    expected_pallets: isNormal && draft.receiving.materialType === "pallets" ? quantity : null,
    expected_cartons: isNormal && draft.receiving.materialType === "cartons" ? quantity : null,
  };
}

export type SummaryLabels = {
  notStarted: string;
  optionalSkipped: string;
  receivingNormal: string;
  receivingReturn: string;
  materialPallets: string;
  materialCartons: string;
  refsOne: string;
  refsMany: string;
};

export function scheduleSummaryValue(args: {
  siteName: string | null;
  dateLabel: string | null;
  startLabel: string | null;
  endLabel: string | null;
  notStarted: string;
}): string {
  const { siteName, dateLabel, startLabel, endLabel, notStarted } = args;
  if (!siteName || !dateLabel) return notStarted;
  if (!startLabel || !endLabel) return `${siteName} · ${dateLabel}`;
  return `${siteName} · ${dateLabel} · ${startLabel}–${endLabel}`;
}

export function cargoSummaryValue(
  draft: RequestFormDraft,
  labels: SummaryLabels,
): string {
  if (!draft.receiving.receivingType && draft.refs.length === 0) return labels.notStarted;
  const refCount = draft.refs.length;
  const refPart =
    refCount === 0
      ? null
      : refCount === 1
        ? labels.refsOne
        : labels.refsMany.replace("{n}", String(refCount));
  if (draft.receiving.receivingType === "return") {
    return [labels.receivingReturn, refPart].filter(Boolean).join(" · ");
  }
  if (draft.receiving.receivingType === "normal") {
    const qty = draft.receiving.quantity.trim();
    const material =
      draft.receiving.materialType === "pallets"
        ? labels.materialPallets
        : draft.receiving.materialType === "cartons"
          ? labels.materialCartons
          : null;
    const qtyPart = qty && material ? `${qty} ${material}` : material;
    return [labels.receivingNormal, qtyPart, refPart].filter(Boolean).join(" · ");
  }
  return refPart ?? labels.notStarted;
}

export function transportSummaryValue(
  draft: RequestFormDraft,
  completed: boolean,
  labels: SummaryLabels,
): string {
  const carrier = draft.carrier.trim();
  const plate = draft.plate.trim();
  if (carrier) return carrier;
  if (plate) return plate;
  if (completed) return labels.optionalSkipped;
  return labels.notStarted;
}

export function notificationsSummaryValue(
  draft: RequestFormDraft,
  completed: boolean,
  labels: SummaryLabels,
): string {
  if (draft.emails.length === 0) {
    return completed ? labels.optionalSkipped : labels.notStarted;
  }
  const first = draft.emails[0];
  if (draft.emails.length === 1) return first;
  return `${first} +${draft.emails.length - 1}`;
}

export function canNavigateToStep(args: {
  target: RequestStepKey;
  active: RequestStepKey | "review";
  visited: ReadonlySet<RequestStepKey>;
  completed: ReadonlySet<RequestStepKey>;
}): boolean {
  const { target, active, visited, completed } = args;
  if (target === active) return true;
  if (completed.has(target) || visited.has(target)) return true;
  return false;
}

export function addEmailUnique(emails: string[], next: string): string[] {
  const key = emailKey(next);
  if (!key) return emails;
  if (emails.some((email) => emailKey(email) === key)) return emails;
  return [...emails, next.trim()];
}

/** Al salir de Notifications / Continue / Submit: vacía, agrega o falla el draft. */
export function commitDraftEmail(
  emails: string[],
  draft: string,
  invalidLabel: string,
): { emails: string[]; draft: string; error: string | null } {
  const value = draft.trim();
  if (!value) {
    return { emails, draft: "", error: null };
  }
  if (!isEmail(value)) {
    return { emails, draft, error: invalidLabel };
  }
  return { emails: addEmailUnique(emails, value), draft: "", error: null };
}

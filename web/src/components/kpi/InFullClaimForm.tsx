"use client";

import { useRef, useState } from "react";
import { ChevronDown, Loader2, Paperclip } from "lucide-react";
import DatePickerField from "@/components/kpi/DatePickerField";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { InFullNovedadPayload } from "@/types/kpi-in-full";

const INPUT_CLASS =
  "w-full rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-2.5 text-sm text-ledger-ink outline-none placeholder:text-ledger-ink-3 focus:border-ledger-ink focus:ring-2 focus:ring-ledger-mid-bar/40";

const SELECT_CLASS = `${INPUT_CLASS} appearance-none pr-9`;

export const IN_FULL_TYPE_OPTIONS = [
  "Missing Part",
  "Shortage",
  "Overage",
  "Damage",
  "Wrong Item",
  "Other",
] as const;

export const IN_FULL_STATUS_OPTIONS = ["Pending", "Approved", "Denied"] as const;

export const IN_FULL_RESPONSIBLE_OPTIONS = ["Quick", "Customer"] as const;

type InFullClaimFormProps = {
  form: InFullNovedadPayload;
  qtyInput: string;
  costInput: string;
  clients: string[];
  submitting: boolean;
  editing?: boolean;
  onFormChange: (next: InFullNovedadPayload) => void;
  onQtyChange: (value: string) => void;
  onCostChange: (value: string) => void;
  onSubmit: () => void;
  onCancel: () => void;
};

function SelectField({
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <div className="relative">
      <select {...props} className={SELECT_CLASS}>
        {children}
      </select>
      <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-quick-gray-light" />
    </div>
  );
}

function FieldLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
      {children}
    </p>
  );
}

export default function InFullClaimForm({
  form,
  qtyInput,
  costInput,
  clients,
  submitting,
  editing = false,
  onFormChange,
  onQtyChange,
  onCostChange,
  onSubmit,
  onCancel,
}: InFullClaimFormProps) {
  const { t } = useTranslation();
  const evidenceRef = useRef<HTMLInputElement>(null);
  const [evidenceName, setEvidenceName] = useState<string | null>(null);

  const autoId = form.orderNumber.trim() ? `#${form.orderNumber.trim()}` : "—";

  return (
    <form
      className="rounded-[6px] border border-ledger-rule bg-ledger-surface p-6 sm:p-8"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-serif text-[20px] font-normal text-ledger-ink">
            {editing ? t("kpi.inFull.formTitleEdit") : t("kpi.inFull.formTitle")}
          </h2>
          <p className="mt-1 text-sm text-quick-gray-light">
            {editing ? t("kpi.inFull.formHintEdit") : t("kpi.inFull.formHint")}
          </p>
        </div>
        <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-quick-gray-light">
          {t("kpi.inFull.autoId")}: {autoId}
        </span>
      </div>

      <section className="space-y-4">
        <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
          {t("kpi.inFull.orderSection")}
        </h3>
        <div className="grid gap-4 md:grid-cols-3">
          <label>
            <FieldLabel>{t("kpi.inFull.labels.customer")}</FieldLabel>
            <SelectField
              value={form.customer}
              onChange={(event) => onFormChange({ ...form, customer: event.target.value })}
            >
              <option value="">{t("kpi.inFull.selectCustomer")}</option>
              {clients.map((client) => (
                <option key={client} value={client}>
                  {client}
                </option>
              ))}
              {form.customer && !clients.includes(form.customer) ? (
                <option value={form.customer}>{form.customer}</option>
              ) : null}
            </SelectField>
          </label>
          <label>
            <FieldLabel>{t("kpi.inFull.labels.order")}</FieldLabel>
            <input
              className={`${INPUT_CLASS} ${editing ? "cursor-not-allowed opacity-60" : ""}`}
              value={form.orderNumber}
              placeholder={t("kpi.inFull.placeholders.order")}
              onChange={(event) => onFormChange({ ...form, orderNumber: event.target.value })}
              required
              readOnly={editing}
            />
          </label>
          <label>
            <FieldLabel>{t("kpi.inFull.labels.responsible")}</FieldLabel>
            <SelectField
              value={form.responsible}
              onChange={(event) => onFormChange({ ...form, responsible: event.target.value })}
            >
              {IN_FULL_RESPONSIBLE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
              {form.responsible &&
              !(IN_FULL_RESPONSIBLE_OPTIONS as readonly string[]).includes(form.responsible) ? (
                <option value={form.responsible}>{form.responsible}</option>
              ) : null}
            </SelectField>
          </label>
          <DatePickerField
            label={t("kpi.inFull.labels.reportDate")}
            value={form.reportDate}
            onChange={(reportDate) => onFormChange({ ...form, reportDate })}
          />
          <DatePickerField
            label={t("kpi.inFull.labels.resolutionDate")}
            value={form.resolutionDate}
            onChange={(resolutionDate) => onFormChange({ ...form, resolutionDate })}
            optional
          />
        </div>
      </section>

      <section className="mt-8 space-y-4">
        <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
          {t("kpi.inFull.itemSection")}
        </h3>
        <div className="grid gap-4 md:grid-cols-3">
          <label>
            <FieldLabel>{t("kpi.inFull.labels.type")}</FieldLabel>
            <SelectField
              value={form.type}
              onChange={(event) => onFormChange({ ...form, type: event.target.value })}
            >
              {IN_FULL_TYPE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
              {form.type && !(IN_FULL_TYPE_OPTIONS as readonly string[]).includes(form.type) ? (
                <option value={form.type}>{form.type}</option>
              ) : null}
            </SelectField>
          </label>
          <label>
            <FieldLabel>{t("kpi.inFull.labels.sku")}</FieldLabel>
            <input
              className={`${INPUT_CLASS} ${editing ? "cursor-not-allowed opacity-60" : ""}`}
              value={form.sku}
              placeholder={t("kpi.inFull.placeholders.sku")}
              onChange={(event) => onFormChange({ ...form, sku: event.target.value })}
              required
              readOnly={editing}
            />
          </label>
          <label>
            <FieldLabel>{t("kpi.inFull.labels.qty")}</FieldLabel>
            <input
              className={INPUT_CLASS}
              inputMode="decimal"
              value={qtyInput}
              onChange={(event) => onQtyChange(event.target.value)}
            />
          </label>
          <label>
            <FieldLabel>{t("kpi.inFull.labels.cost")}</FieldLabel>
            <div className="relative">
              <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-quick-gray-light">
                $
              </span>
              <input
                className={`${INPUT_CLASS} pl-7`}
                inputMode="decimal"
                placeholder="0.00"
                value={costInput}
                onChange={(event) => onCostChange(event.target.value)}
              />
            </div>
            <p className="mt-1 text-[11px] text-quick-gray-light">{t("kpi.inFull.costHint")}</p>
          </label>
          <div className="md:col-span-2">
            <FieldLabel>{t("kpi.inFull.labels.status")}</FieldLabel>
            <div className="flex flex-wrap gap-2">
              {IN_FULL_STATUS_OPTIONS.map((status) => {
                const selected = form.status === status;
                return (
                  <button
                    key={status}
                    type="button"
                    onClick={() => onFormChange({ ...form, status })}
                    className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${
                      selected
                        ? "bg-ledger-ink text-[#F4F1E8]"
                        : "border border-white/15 bg-transparent text-quick-gray-light hover:border-quick-yellow/40 hover:text-white"
                    }`}
                  >
                    {t(`kpi.inFull.status.${status.toLowerCase()}`)}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      <section className="mt-8 space-y-4">
        <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
          {t("kpi.inFull.supportSection")}
        </h3>
        <div className="grid gap-4 lg:grid-cols-2">
          <label>
            <FieldLabel>{t("kpi.inFull.labels.comments")}</FieldLabel>
            <textarea
              className={`${INPUT_CLASS} min-h-[120px] resize-y`}
              placeholder={t("kpi.inFull.placeholders.comments")}
              value={form.comments}
              onChange={(event) => onFormChange({ ...form, comments: event.target.value })}
            />
          </label>
          <div>
            <FieldLabel>{t("kpi.inFull.labels.evidence")}</FieldLabel>
            <button
              type="button"
              onClick={() => evidenceRef.current?.click()}
              className="flex min-h-[120px] w-full flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-white/15 bg-quick-black/30 px-4 py-6 text-center transition hover:border-quick-yellow/40"
            >
              <Paperclip className="h-5 w-5 text-quick-yellow/80" />
              <span className="text-sm text-quick-gray-light">
                {evidenceName || t("kpi.inFull.placeholders.evidence")}
              </span>
            </button>
            <input
              ref={evidenceRef}
              type="file"
              className="hidden"
              accept="image/*,video/*,.pdf"
              onChange={(event) => {
                const file = event.target.files?.[0];
                setEvidenceName(file?.name ?? null);
              }}
            />
          </div>
        </div>
      </section>

      <div className="mt-8 flex flex-wrap justify-end gap-3 border-t border-white/10 pt-5">
        <button
          type="button"
          onClick={() => {
            setEvidenceName(null);
            onCancel();
          }}
          className="rounded-lg border border-white/15 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-white/5"
        >
          {t("kpi.inFull.cancel")}
        </button>
        <button type="submit" disabled={submitting} className="btn-primary px-5 py-2.5 disabled:opacity-50">
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          {editing ? t("kpi.inFull.saveEdit") : t("kpi.inFull.save")}
        </button>
      </div>
    </form>
  );
}

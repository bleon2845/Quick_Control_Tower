"use client";

import { ChevronDown, Loader2, X } from "lucide-react";
import { IN_FULL_RESPONSIBLE_OPTIONS } from "@/components/kpi/InFullClaimForm";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { OnTimeJustificationPayload } from "@/types/kpi-on-time";

const INPUT_CLASS =
  "w-full rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-2.5 text-sm text-ledger-ink outline-none placeholder:text-ledger-ink-3 focus:border-ledger-ink focus:ring-2 focus:ring-ledger-mid-bar/40";

const SELECT_CLASS = `${INPUT_CLASS} appearance-none pr-9`;

export const ON_TIME_RESPONSIBLE_OPTIONS = IN_FULL_RESPONSIBLE_OPTIONS;

export const ON_TIME_NOVEDAD_OPTIONS = [
  "Retraso en Asignación de Vehículo",
  "Cliente Modifica Fecha de Entrega",
] as const;

type OnTimeClaimFormProps = {
  form: OnTimeJustificationPayload;
  orderLabel: string;
  submitting: boolean;
  onFormChange: (next: OnTimeJustificationPayload) => void;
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

export default function OnTimeClaimForm({
  form,
  orderLabel,
  submitting,
  onFormChange,
  onSubmit,
  onCancel,
}: OnTimeClaimFormProps) {
  const { t } = useTranslation();

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-4"
      role="presentation"
      onClick={() => {
        if (!submitting) onCancel();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="on-time-justification-title"
        className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-[8px] border border-ledger-rule bg-white p-6 shadow-[0_16px_40px_rgba(28,27,25,0.18)]"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <h2 id="on-time-justification-title" className="font-serif text-xl text-ledger-ink">
              {t("kpi.onTime.modalTitle")}
            </h2>
            <p className="mt-1 text-xs text-ledger-ink-2">{t("kpi.onTime.modalHint")}</p>
            <p className="mt-2 text-sm font-semibold text-ledger-ink">{orderLabel}</p>
          </div>
          <button
            type="button"
            onClick={onCancel}
            disabled={submitting}
            className="rounded-[4px] p-2 text-ledger-ink-2 transition hover:bg-ledger-paper hover:text-ledger-ink disabled:opacity-40"
            aria-label={t("kpi.onTime.cancel")}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          <label className="block">
            <FieldLabel>{t("kpi.onTime.labels.novedad")}</FieldLabel>
            <SelectField
              value={form.novedad}
              onChange={(event) => onFormChange({ ...form, novedad: event.target.value })}
            >
              <option value="">{t("kpi.onTime.selectNovedad")}</option>
              {ON_TIME_NOVEDAD_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
              {form.novedad &&
              !(ON_TIME_NOVEDAD_OPTIONS as readonly string[]).includes(form.novedad) ? (
                <option value={form.novedad}>{form.novedad}</option>
              ) : null}
            </SelectField>
          </label>

          <label className="block">
            <FieldLabel>{t("kpi.onTime.labels.responsible")}</FieldLabel>
            <SelectField
              value={form.responsible}
              onChange={(event) => onFormChange({ ...form, responsible: event.target.value })}
            >
              {ON_TIME_RESPONSIBLE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
              {form.responsible &&
              !(ON_TIME_RESPONSIBLE_OPTIONS as readonly string[]).includes(form.responsible) ? (
                <option value={form.responsible}>{form.responsible}</option>
              ) : null}
            </SelectField>
          </label>

          <label className="block">
            <FieldLabel>{t("kpi.onTime.labels.observation")}</FieldLabel>
            <textarea
              className={`${INPUT_CLASS} min-h-[120px] resize-y`}
              placeholder={t("kpi.onTime.placeholders.observation")}
              value={form.observation}
              onChange={(event) => onFormChange({ ...form, observation: event.target.value })}
            />
          </label>

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onCancel}
              disabled={submitting}
              className="rounded-lg border border-ledger-rule px-5 py-2.5 text-sm font-semibold text-ledger-ink transition hover:bg-ledger-paper disabled:opacity-50"
            >
              {t("kpi.onTime.cancel")}
            </button>
            <button type="submit" disabled={submitting} className="btn-primary px-5 py-2.5 disabled:opacity-50">
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              {t("kpi.onTime.saveJustification")}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

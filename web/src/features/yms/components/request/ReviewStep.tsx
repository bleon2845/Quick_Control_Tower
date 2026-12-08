"use client";

import type { ReactNode, Ref } from "react";
import {
  REF_LABELS,
  formatDurationText,
  vehicleTypeLabel,
  type RequestFormDraft,
  type RequestStepKey,
} from "@/features/yms/model/request-form";
import { formatSiteTime } from "@/features/yms/model/format";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";

type ReviewStepProps = {
  draft: RequestFormDraft;
  siteName: string;
  clientName: string | null;
  timeZone: string;
  locale: string;
  formError: string | null;
  busy: boolean;
  /** Tras éxito: bloquea reenvío mientras el modal de confirmación está abierto. */
  submitLocked?: boolean;
  titleRef?: Ref<HTMLHeadingElement>;
  onEdit: (key: RequestStepKey) => void;
  onSubmit: () => void;
};

function dash(value: string | null | undefined): string {
  const trimmed = (value ?? "").trim();
  return trimmed.length > 0 ? trimmed : "—";
}

function Pair({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: ReactNode;
  mono?: boolean;
}) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-semibold uppercase tracking-[0.04em] text-cabina-t3">{label}</dt>
      <dd
        className={`mt-0.5 truncate text-[13px] font-medium text-cabina-t1 ${
          mono ? "font-mono tabular-nums" : ""
        }`}
      >
        {value}
      </dd>
    </div>
  );
}

function SectionRow({
  title,
  onEdit,
  editLabel,
  children,
}: {
  title: string;
  onEdit: () => void;
  editLabel: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 border-b border-cabina-b1 px-4 py-4 last:border-b-0 sm:flex-row sm:items-start">
      <h3 className="w-[7.5rem] shrink-0 text-[13px] font-semibold text-cabina-t1">{title}</h3>
      <dl className="grid min-w-0 flex-1 grid-cols-2 gap-x-3 gap-y-3 sm:grid-cols-3">{children}</dl>
      <Button type="button" variant="ghost" className="shrink-0 self-start" onClick={onEdit}>
        {editLabel}
      </Button>
    </div>
  );
}

export function ReviewStep({
  draft,
  siteName,
  clientName,
  timeZone,
  locale,
  formError,
  busy,
  submitLocked = false,
  titleRef,
  onEdit,
  onSubmit,
}: ReviewStepProps) {
  const { t } = useTranslation();
  const startLabel = draft.startAt ? formatSiteTime(draft.startAt, timeZone, locale) : null;
  const endLabel = draft.endAt ? formatSiteTime(draft.endAt, timeZone, locale) : null;
  const timeRange =
    startLabel && endLabel ? `${startLabel} – ${endLabel}` : startLabel || endLabel || "—";
  const timeArrow =
    startLabel && endLabel ? `${startLabel} → ${endLabel}` : startLabel || endLabel || "—";
  const duration =
    draft.startAt && draft.endAt
      ? formatDurationText(
          Math.round((new Date(draft.endAt).getTime() - new Date(draft.startAt).getTime()) / 60_000),
        )
      : "—";
  const receiving =
    draft.receiving.receivingType === "normal"
      ? t("yms.form.receivingNormal")
      : draft.receiving.receivingType === "return"
        ? t("yms.form.receivingReturn")
        : "—";
  const material =
    draft.receiving.materialType === "pallets"
      ? t("yms.form.materialPallets")
      : draft.receiving.materialType === "cartons"
        ? t("yms.form.materialCartons")
        : null;
  const dateLabel = draft.day
    ? new Intl.DateTimeFormat(locale, {
        weekday: "short",
        month: "short",
        day: "numeric",
        timeZone: "UTC",
      }).format(new Date(`${draft.day}T00:00:00Z`))
    : "—";
  const vehicleLabel = vehicleTypeLabel(draft.vehicleType, t);
  const hasTransport = Boolean(
    draft.carrier.trim() ||
      draft.vehicleType.trim() ||
      draft.container.trim() ||
      draft.driverName.trim() ||
      draft.driverPhone.trim() ||
      draft.plate.trim(),
  );
  const cargoSummary =
    draft.receiving.receivingType === "return"
      ? t("yms.form.receivingReturn")
      : draft.receiving.quantity.trim() && material
        ? `${draft.receiving.quantity.trim()} ${material.toLowerCase()}`
        : null;
  const firstRef = draft.refs[0];
  const refSummary = firstRef
    ? draft.refs.length > 1
      ? `${REF_LABELS[firstRef.type]} ${firstRef.value} +${draft.refs.length - 1}`
      : `${REF_LABELS[firstRef.type]} ${firstRef.value}`
    : null;
  const vehicleSummary = [vehicleLabel || null, draft.plate.trim() || null].filter(Boolean).join(" · ") || null;

  return (
    <div className="space-y-4">
      <h2
        ref={titleRef}
        tabIndex={-1}
        className="text-[20px] font-semibold text-cabina-t1 outline-none"
      >
        {t("yms.form.reviewTitle")}
      </h2>

      <div className="grid items-stretch gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
          <SectionRow
            title={t("yms.form.steps.schedule")}
            editLabel={t("yms.form.editStep")}
            onEdit={() => onEdit("schedule")}
          >
            <Pair label={t("yms.form.site")} value={dash(siteName)} />
            <Pair label={t("yms.form.client")} value={dash(clientName)} />
            <Pair
              label={t("yms.form.operationType")}
              value={t(`yms.direction.${draft.direction}`)}
            />
            <Pair label={t("yms.form.date")} value={dateLabel} />
            <Pair label={t("yms.form.timeWindow")} value={timeRange} mono />
            <Pair label={t("yms.form.duration")} value={duration} />
          </SectionRow>

          <SectionRow
            title={t("yms.form.steps.cargo")}
            editLabel={t("yms.form.editStep")}
            onEdit={() => onEdit("cargo")}
          >
            <Pair label={t("yms.form.receivingType")} value={receiving} />
            {draft.receiving.receivingType === "normal" ? (
              <>
                <Pair label={t("yms.form.materialType")} value={dash(material)} />
                <Pair label={t("yms.form.quantity")} value={dash(draft.receiving.quantity)} />
              </>
            ) : null}
            <div className="col-span-2 min-w-0 sm:col-span-3">
              <dt className="text-[11px] font-semibold uppercase tracking-[0.04em] text-cabina-t3">
                {t("yms.form.references")}
              </dt>
              <dd className="mt-1 flex flex-wrap gap-1.5">
                {draft.refs.length === 0 ? (
                  <span className="text-[13px] font-medium text-cabina-t1">—</span>
                ) : (
                  draft.refs.map((ref) => (
                    <span
                      key={`${ref.type}-${ref.value}`}
                      className="inline-flex items-center gap-1 rounded-md border border-cabina-b2 bg-cabina-s2 px-2 py-0.5 text-[12px]"
                    >
                      <span className="font-mono font-semibold text-cabina-y-ink">
                        {REF_LABELS[ref.type]}
                      </span>
                      <span className="font-medium text-cabina-t1">{ref.value}</span>
                    </span>
                  ))
                )}
              </dd>
            </div>
          </SectionRow>

          <SectionRow
            title={t("yms.form.steps.transport")}
            editLabel={t("yms.form.editStep")}
            onEdit={() => onEdit("transport")}
          >
            {hasTransport ? (
              <>
                <Pair label={t("yms.form.carrier")} value={dash(draft.carrier)} />
                <Pair label={t("yms.form.vehicleType")} value={dash(vehicleLabel)} />
                <Pair label={t("yms.form.container")} value={dash(draft.container)} mono />
                <Pair label={t("yms.form.driverName")} value={dash(draft.driverName)} />
                <Pair label={t("yms.form.driverPhone")} value={dash(draft.driverPhone)} mono />
                <Pair label={t("yms.form.plate")} value={dash(draft.plate)} mono />
              </>
            ) : (
              <p className="col-span-2 text-[13px] text-cabina-t2 sm:col-span-3">
                {t("yms.form.noTransportDetails")}
              </p>
            )}
          </SectionRow>

          <SectionRow
            title={t("yms.form.steps.notifications")}
            editLabel={t("yms.form.editStep")}
            onEdit={() => onEdit("notifications")}
          >
            <div className="col-span-2 min-w-0 sm:col-span-3">
              <dt className="text-[11px] font-semibold uppercase tracking-[0.04em] text-cabina-t3">
                {t("yms.form.emails")}
              </dt>
              <dd className="mt-0.5 space-y-0.5 text-[13px] font-medium text-cabina-t1">
                {draft.emails.length === 0
                  ? "—"
                  : draft.emails.map((email) => (
                      <span key={email} className="block truncate">
                        {email}
                      </span>
                    ))}
              </dd>
            </div>
            <Pair label={t("yms.form.notes")} value={dash(draft.notes)} />
          </SectionRow>
        </section>

        <aside className="flex flex-col rounded-xl bg-cabina-y p-5 text-cabina-on-y shadow-card">
          <p className="text-[11px] font-bold uppercase tracking-[0.18em]">
            {t("yms.form.yourRequest")}
          </p>
          <p className="mt-3 text-[14px] font-semibold">
            {[siteName, clientName].filter(Boolean).join(" · ")}
          </p>
          <p className="mt-3 text-[30px] font-bold leading-[1.05]">{dateLabel}</p>
          <p className="font-mono text-[30px] font-bold leading-[1.05] tabular-nums">{timeArrow}</p>
          <p className="mt-2 text-[13px] font-semibold">
            {duration} · {t(`yms.direction.${draft.direction}`)} · {receiving}
          </p>
          <div className="my-4 border-t border-dashed border-cabina-on-y opacity-25" />
          <dl className="space-y-1.5 text-[13px] font-semibold">
            {cargoSummary ? (
              <div className="flex justify-between gap-3">
                <dt className="opacity-55">{t("yms.form.steps.cargo")}</dt>
                <dd className="text-right">{cargoSummary}</dd>
              </div>
            ) : null}
            {refSummary ? (
              <div className="flex justify-between gap-3">
                <dt className="opacity-55">{t("yms.form.referenceSingular")}</dt>
                <dd className="text-right">{refSummary}</dd>
              </div>
            ) : null}
            {vehicleSummary ? (
              <div className="flex justify-between gap-3">
                <dt className="opacity-55">{t("yms.form.vehicleType")}</dt>
                <dd className="text-right">{vehicleSummary}</dd>
              </div>
            ) : null}
            {draft.driverName.trim() ? (
              <div className="flex justify-between gap-3">
                <dt className="opacity-55">{t("yms.form.driverName")}</dt>
                <dd className="text-right">{draft.driverName.trim()}</dd>
              </div>
            ) : null}
            {draft.emails.length > 0 ? (
              <div className="flex justify-between gap-3">
                <dt className="opacity-55">{t("yms.form.steps.notifications")}</dt>
                <dd className="text-right">
                  {draft.emails.length === 1
                    ? t("yms.form.emailCountOne")
                    : t("yms.form.emailCountMany").replace("{n}", String(draft.emails.length))}
                </dd>
              </div>
            ) : null}
          </dl>

          <div className="mt-auto">
            {formError ? (
              <p
                className="mt-4 rounded-lg border border-cabina-neg bg-[var(--wash-hot)] px-3 py-2 text-[13px] text-cabina-neg"
                role="alert"
              >
                {formError}
              </p>
            ) : null}

            <Button
              type="button"
              variant="ink"
              size="lg"
              className="mt-5 w-full"
              busy={busy}
              disabled={busy || submitLocked}
              onClick={onSubmit}
            >
              {busy ? t("yms.form.sendingRequest") : t("yms.form.submitRequest")}
            </Button>
            <p className="mt-3 text-[12px] opacity-70">{t("yms.form.submitHint")}</p>
          </div>
        </aside>
      </div>
    </div>
  );
}

"use client";

import { useState, type ReactNode } from "react";
import {
  Activity,
  CalendarClock,
  History,
  Mail,
  Package,
  Truck,
  type LucideIcon,
} from "lucide-react";
import { AppointmentActionsBar } from "@/features/yms/components/AppointmentActionsBar";
import { DriverPlateForm } from "@/features/yms/components/DriverPlateForm";
import { StatusTimeline } from "@/features/yms/components/StatusTimeline";
import { useAuth } from "@/context/AuthContext";
import { fillTemplate, formatSiteDate, formatSiteTime } from "@/features/yms/model/format";
import { formatDurationText, vehicleTypeLabel } from "@/features/yms/model/request-form";
import { appointmentBadgeTone } from "@/features/yms/model/status";
import type { AppointmentDetail as Detail } from "@/features/yms/model/types";
import { useAppointment } from "@/features/yms/hooks/useYms";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useDelayedLoading } from "@/shared/hooks/use-delayed-loading";
import { DetailPanel } from "@/shared/ui/detail-panel";
import { QLoader } from "@/shared/ui/q-loader";
import { ErrorState } from "@/shared/ui/state-message";
import { StatusBadge } from "@/shared/ui/status-badge";

type AppointmentDetailPanelProps = {
  number: string | null;
  siteName?: string;
  dockCodeById?: Map<number, string>;
  onClose: () => void;
};

function statusMap(t: (key: string) => string): Record<string, string> {
  return {
    requested: t("yms.status.requested"),
    confirmed: t("yms.status.confirmed"),
    arrived: t("yms.status.arrived"),
    at_dock: t("yms.status.atDock"),
    completed: t("yms.status.completed"),
    no_show: t("yms.status.noShow"),
    cancelled: t("yms.status.cancelled"),
    rejected: t("yms.status.rejected"),
  };
}

function sourceLabel(source: string, t: (key: string) => string): string {
  switch (source) {
    case "manual":
      return t("yms.detail.sourceManual");
    case "email_agent":
      return t("yms.detail.sourceEmail");
    case "client_portal":
      return t("yms.detail.sourcePortal");
    case "file":
      return t("yms.detail.sourceFile");
    case "mintsoft":
      return t("yms.detail.sourceMintsoft");
    default:
      return source;
  }
}

function Field({
  label,
  value,
  mono = false,
  muted = false,
  bold = false,
  className = "",
}: {
  label: string;
  value: ReactNode;
  mono?: boolean;
  muted?: boolean;
  bold?: boolean;
  className?: string;
}) {
  return (
    <div className={className}>
      <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">{label}</p>
      <p
        className={`mt-0.5 text-[13px] ${muted ? "text-cabina-t2" : "text-cabina-t1"} ${
          mono ? "font-mono tabular-nums" : ""
        } ${bold ? "font-semibold" : ""}`}
      >
        {value || "—"}
      </p>
    </div>
  );
}

function DetailSection({
  icon: Icon,
  title,
  children,
  aside,
}: {
  icon: LucideIcon;
  title: string;
  children: ReactNode;
  aside?: ReactNode;
}) {
  return (
    <section className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <div className="flex items-center gap-2 border-b border-cabina-b1 bg-cabina-s2 px-4 py-2.5">
        <Icon className="h-3.5 w-3.5 shrink-0 text-cabina-y-ink" aria-hidden />
        <h3 className="min-w-0 flex-1 text-[11px] font-semibold uppercase tracking-[0.06em] text-cabina-t2">
          {title}
        </h3>
        {aside}
      </div>
      <div className="p-4">{children}</div>
    </section>
  );
}

function dockCode(
  id: number | null | undefined,
  dockCodeById?: Map<number, string>,
): string | null {
  if (id == null) return null;
  return dockCodeById?.get(id) ?? String(id);
}

function DetailBody({
  detail,
  siteName,
  dockCodeById,
}: {
  detail: Detail;
  siteName?: string;
  dockCodeById?: Map<number, string>;
}) {
  const { t, locale } = useTranslation();
  const { hasFeature, user } = useAuth();
  const tz = detail.site_timezone;
  const quantity =
    detail.material_type === "cartons" ? detail.expected_cartons : detail.expected_pallets;
  const mayModify =
    user?.userType === "client"
      ? hasFeature("yms", "create_request", { write: true })
      : hasFeature("yms", "modify", { write: true });
  const canEditDriver =
    (detail.status === "requested" || detail.status === "confirmed") && mayModify;
  const isClient = user?.userType === "client";
  const statuses = statusMap(t);
  const durationMinutes = Math.round(
    (new Date(detail.end_at).getTime() - new Date(detail.start_at).getTime()) / 60_000,
  );
  const suggestedCode = dockCode(detail.suggested_dock_id, dockCodeById);
  const assignedCode = dockCode(detail.dock_id, dockCodeById);

  let suggestedValue: ReactNode;
  let suggestedMuted = false;
  let suggestedMono = false;
  if (suggestedCode) {
    suggestedValue = suggestedCode;
    suggestedMono = true;
  } else if (detail.status === "requested") {
    suggestedValue = t("yms.detail.suggestedDockPending");
    suggestedMuted = true;
  } else if (detail.status === "rejected" || detail.status === "cancelled") {
    suggestedValue = "—";
  } else {
    suggestedValue = "—";
  }

  let assignedValue: ReactNode;
  let assignedMuted = false;
  let assignedMono = false;
  let assignedBold = false;
  if (assignedCode) {
    assignedValue = assignedCode;
    assignedMono = true;
    assignedBold = true;
  } else if (detail.status === "requested" || detail.status === "confirmed") {
    assignedValue = t("yms.detail.assignedDockPending");
    assignedMuted = true;
  } else {
    assignedValue = "—";
  }

  return (
    <div className="min-h-full space-y-3 bg-cabina-bg p-4 pb-8">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge
            label={statuses[detail.status] ?? detail.status}
            tone={appointmentBadgeTone(detail.status)}
          />
          <span className="text-[13px] text-cabina-t2">
            {detail.client_name} · {siteName ?? `Site ${detail.site_id}`}
          </span>
        </div>
        <div>
          <p className="text-[18px] font-semibold text-cabina-t1">
            {formatSiteDate(detail.start_at, tz, locale)}
          </p>
          <p className="font-mono text-[18px] font-semibold tabular-nums text-cabina-t1">
            {formatSiteTime(detail.start_at, tz, locale)} – {formatSiteTime(detail.end_at, tz, locale)}
          </p>
        </div>
        {(detail.reschedule_count > 0 || detail.arrived_late) && (
          <div className="flex flex-wrap gap-1.5">
            {detail.reschedule_count > 0 ? (
              <span className="rounded-md border border-cabina-b2 bg-cabina-s1 px-2 py-0.5 text-[11px] font-medium text-cabina-t2">
                {fillTemplate(t("yms.detail.rescheduledTimes"), { n: detail.reschedule_count })}
              </span>
            ) : null}
            {detail.arrived_late ? (
              <span className="rounded-md border border-cabina-neg bg-[var(--wash-hot)] px-2 py-0.5 text-[11px] font-medium text-cabina-neg">
                {t("yms.detail.arrivedLate")}
              </span>
            ) : null}
          </div>
        )}
      </div>

      <DetailSection icon={CalendarClock} title={t("yms.detail.sectionSchedule")}>
        <div className="grid grid-cols-2 gap-x-4 gap-y-3">
          <Field label={t("yms.form.date")} value={formatSiteDate(detail.start_at, tz, locale)} />
          <Field
            label={t("yms.form.timeWindow")}
            value={`${formatSiteTime(detail.start_at, tz, locale)} – ${formatSiteTime(detail.end_at, tz, locale)}`}
            mono
          />
          <Field label={t("yms.form.duration")} value={formatDurationText(durationMinutes)} />
          <Field
            label={t("yms.form.operationType")}
            value={t(
              detail.direction === "outbound"
                ? "yms.direction.outbound"
                : "yms.direction.inbound",
            )}
          />
          <Field label={t("yms.detail.site")} value={siteName ?? String(detail.site_id)} />
          {isClient ? (
            <p className="col-span-2 text-[13px] text-cabina-t2">{t("yms.detail.dockHiddenForClient")}</p>
          ) : (
            <>
              <Field
                label={t("yms.detail.suggestedDock")}
                value={suggestedValue}
                mono={suggestedMono}
                muted={suggestedMuted}
              />
              <Field
                label={t("yms.detail.assignedDock")}
                value={assignedValue}
                mono={assignedMono}
                muted={assignedMuted}
                bold={assignedBold}
              />
            </>
          )}
          {detail.arrived_at ? (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
                {t("yms.detail.arrivedAt")}
              </p>
              <p className="mt-0.5 flex flex-wrap items-center gap-1.5 font-mono text-[13px] tabular-nums text-cabina-t1">
                {formatSiteTime(detail.arrived_at, tz, locale)}
                {detail.arrived_late ? (
                  <span className="rounded-md border border-cabina-neg bg-[var(--wash-hot)] px-1.5 py-0.5 font-sans text-[11px] font-medium text-cabina-neg">
                    {t("yms.detail.lateBadge")}
                  </span>
                ) : null}
              </p>
            </div>
          ) : null}
          {detail.docked_at ? (
            <Field
              label={t("yms.detail.dockedAt")}
              value={formatSiteTime(detail.docked_at, tz, locale)}
              mono
            />
          ) : null}
          {detail.completed_at ? (
            <Field
              label={t("yms.detail.completedAt")}
              value={formatSiteTime(detail.completed_at, tz, locale)}
              mono
            />
          ) : null}
        </div>
      </DetailSection>

      <DetailSection icon={Activity} title={t("yms.detail.sectionStatus")}>
        <StatusTimeline
          items={detail.state_durations}
          history={detail.status_history}
          timeZone={tz}
          locale={locale}
          statusLabels={statuses}
          revertLabel={t("yms.detail.revert")}
          minutesLabel={t("yms.detail.minutes")}
        />
      </DetailSection>

      <DetailSection icon={Package} title={t("yms.detail.sectionCargo")}>
        <div className="grid grid-cols-2 gap-x-4 gap-y-3">
          <Field
            label={t("yms.form.receivingType")}
            value={
              detail.receiving_type === "return"
                ? t("yms.form.receivingReturn")
                : detail.receiving_type === "normal"
                  ? t("yms.form.receivingNormal")
                  : null
            }
          />
          {detail.receiving_type === "normal" ? (
            <>
              <Field
                label={t("yms.form.materialType")}
                value={
                  detail.material_type === "cartons"
                    ? t("yms.form.materialCartons")
                    : detail.material_type === "pallets"
                      ? t("yms.form.materialPallets")
                      : null
                }
              />
              <Field
                label={t("yms.form.quantity")}
                value={quantity == null ? null : String(quantity)}
              />
            </>
          ) : null}
        </div>
        <div className="mt-3">
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
            {t("yms.detail.references")}
          </p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {detail.references.length === 0 ? (
              <span className="text-[13px] text-cabina-t1">—</span>
            ) : (
              detail.references.map((ref) => (
                <span
                  key={`${ref.type}-${ref.value}`}
                  className="inline-flex items-center gap-1 rounded-md border border-cabina-b2 bg-cabina-s2 px-2 py-0.5 text-[12px]"
                >
                  <span className="font-mono font-semibold text-cabina-y-ink">
                    {ref.type.toUpperCase()}
                  </span>
                  <span className="font-medium text-cabina-t1">{ref.value}</span>
                </span>
              ))
            )}
          </div>
        </div>
      </DetailSection>

      <DetailSection icon={Truck} title={t("yms.detail.sectionTransport")}>
        <div className="grid grid-cols-2 gap-x-4 gap-y-3">
          <Field label={t("yms.form.carrier")} value={detail.carrier} />
          <Field
            label={t("yms.form.vehicleType")}
            value={detail.vehicle_type ? vehicleTypeLabel(detail.vehicle_type, t) : null}
          />
          <Field label={t("yms.form.container")} value={detail.container_or_trailer} />
          {!canEditDriver ? (
            <>
              <Field label={t("yms.form.driverName")} value={detail.driver_name} />
              <Field label={t("yms.form.driverPhone")} value={detail.driver_phone} mono />
              <Field label={t("yms.form.plate")} value={detail.plate} mono />
              {detail.captured_plate &&
              detail.captured_plate.trim().toUpperCase() !==
                (detail.plate ?? "").trim().toUpperCase() ? (
                <Field
                  label={t("yms.detail.capturedPlate")}
                  value={detail.captured_plate}
                  mono
                />
              ) : null}
            </>
          ) : null}
        </div>
        {canEditDriver ? (
          <div className="mt-4 border-t border-cabina-b1 pt-4">
            <DriverPlateForm detail={detail} />
          </div>
        ) : null}
      </DetailSection>

      <DetailSection icon={Mail} title={t("yms.detail.sectionNotifications")}>
        <div className="grid grid-cols-2 gap-x-4 gap-y-3">
          <Field
            label={t("yms.detail.emails")}
            value={detail.notify_emails.length ? detail.notify_emails.join(", ") : null}
            className="col-span-2"
          />
          <Field
            label={t("yms.form.notes")}
            value={detail.notes}
            className="col-span-2"
          />
        </div>
      </DetailSection>

      {detail.schedule_history.length > 0 ? (
        <DetailSection icon={History} title={t("yms.detail.sectionRescheduleHistory")}>
          <ul className="space-y-2">
            {detail.schedule_history.map((item) => (
              <li
                key={item.occurred_at}
                className="rounded-lg border border-cabina-b1 bg-cabina-s2 px-3 py-2 text-[12.5px]"
              >
                <p className="text-cabina-t1">
                  {formatSiteTime(item.previous_start, tz, locale)}–
                  {formatSiteTime(item.previous_end, tz, locale)}
                  {" → "}
                  {formatSiteTime(item.new_start, tz, locale)}–
                  {formatSiteTime(item.new_end, tz, locale)}
                </p>
                <p className="text-cabina-t2">
                  {item.reason_code ?? "—"} · {formatSiteDate(item.occurred_at, tz, locale)}{" "}
                  {formatSiteTime(item.occurred_at, tz, locale)}
                </p>
              </li>
            ))}
          </ul>
        </DetailSection>
      ) : null}

      <p className="text-[12px] text-cabina-t3">
        {t("yms.detail.source")}: {sourceLabel(detail.source, t)}
      </p>
    </div>
  );
}

export function AppointmentDetailPanel({
  number,
  siteName,
  dockCodeById,
  onClose,
}: AppointmentDetailPanelProps) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const query = useAppointment(number);
  const [actionDialogOpen, setActionDialogOpen] = useState(false);
  const open = Boolean(number);
  const detailLoading = query.isLoading && !query.isError;
  const showDetailLoader = useDelayedLoading(detailLoading);

  const detail = !query.isError && !showDetailLoader ? query.data : undefined;

  return (
    <DetailPanel
      open={open}
      title={number ?? ""}
      titleMono
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
      closeOnEscape={!actionDialogOpen}
      presentation="overlay"
      panelClassName="max-w-[520px]"
      footer={
        detail ? (
          <AppointmentActionsBar
            detail={detail}
            isClient={user?.userType === "client"}
            dockCodeById={dockCodeById}
            onRefetch={() => query.refetch()}
            onDialogOpenChange={setActionDialogOpen}
          />
        ) : null
      }
    >
      {showDetailLoader ? (
        <div className="flex min-h-40 items-center justify-center py-8">
          <QLoader size="md" label={t("yms.detail.loading")} />
        </div>
      ) : null}
      {query.isError ? (
        <ErrorState
          title={t("yms.detail.loadError")}
          detail={t("yms.detail.loadError")}
          retryLabel={t("yms.retry")}
          onRetry={() => void query.refetch()}
        />
      ) : null}
      {detail ? (
        <div className="-m-4 min-h-full bg-cabina-bg p-4">
          <DetailBody detail={detail} siteName={siteName} dockCodeById={dockCodeById} />
        </div>
      ) : null}
      {!detailLoading && !showDetailLoader && !query.isError && !query.data && number ? (
        <p className="p-4 text-[13px] text-cabina-t2">
          {fillTemplate(t("yms.detail.notFound"), { number })}
        </p>
      ) : null}
    </DetailPanel>
  );
}

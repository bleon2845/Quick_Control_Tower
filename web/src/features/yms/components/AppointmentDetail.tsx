"use client";

import { DriverPlateForm } from "@/features/yms/components/DriverPlateForm";
import { useAuth } from "@/context/AuthContext";
import { StatusTimeline } from "@/features/yms/components/StatusTimeline";
import {
  fillTemplate,
  formatSiteDateTimeRange,
  formatSiteTime,
  formatSiteDate,
} from "@/features/yms/model/format";
import { appointmentBadgeTone } from "@/features/yms/model/status";
import type { AppointmentDetail as Detail } from "@/features/yms/model/types";
import { useAppointment } from "@/features/yms/hooks/useYms";
import { useTranslation } from "@/i18n/LanguageProvider";
import { DetailPanel } from "@/shared/ui/detail-panel";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";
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
  const quantity = detail.material_type === "cartons" ? detail.expected_cartons : detail.expected_pallets;
  // Cliente dueño: create_request; personal: modify (solo requested|confirmed).
  const mayModify =
    user?.userType === "client"
      ? hasFeature("yms", "create_request", { write: true })
      : hasFeature("yms", "modify", { write: true });
  const canEditDriver = (detail.status === "requested" || detail.status === "confirmed") && mayModify
  const statuses = statusMap(t);
  const dockId = detail.dock_id ?? detail.suggested_dock_id;
  const dockLabel =
    dockId == null ? "—" : (dockCodeById?.get(dockId) ?? String(dockId));

  return (
    <div className="space-y-5 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge label={statuses[detail.status] ?? detail.status} tone={appointmentBadgeTone(detail.status)} />
        <span className="text-[13px] text-cabina-t2">
          {detail.client_name} · {siteName ?? `Site ${detail.site_id}`}
        </span>
      </div>
      <p className="text-[13px] text-cabina-t1">
        {formatSiteDateTimeRange(detail.start_at, detail.end_at, tz, locale)}
        {dockId != null ? ` · ${t("yms.detail.dock")} ${dockLabel}` : ""}
      </p>

      <section>
        <h3 className="mb-2 text-[13.5px] font-semibold text-cabina-t1">{t("yms.detail.timeline")}</h3>
        <StatusTimeline
          items={detail.state_durations}
          history={detail.status_history}
          timeZone={tz}
          locale={locale}
          statusLabels={statuses}
          revertLabel={t("yms.detail.revert")}
          minutesLabel={t("yms.detail.minutes")}
        />
      </section>

      <section className="grid gap-3 sm:grid-cols-2">
        <Field label={t("yms.detail.client")} value={detail.client_name} />
        <Field label={t("yms.detail.site")} value={siteName ?? String(detail.site_id)} />
        <Field
          label={t("yms.detail.scheduled")}
          value={formatSiteDateTimeRange(detail.start_at, detail.end_at, tz, locale)}
        />
        <Field label={t("yms.detail.dock")} value={dockLabel} />
        <Field label={t("yms.detail.source")} value={detail.source} />
      </section>

      <section>
        <h3 className="mb-2 text-[13.5px] font-semibold text-cabina-t1">{t("yms.detail.references")}</h3>
        {detail.references.length === 0 ? (
          <p className="text-[12.5px] text-cabina-t2">—</p>
        ) : (
          <ul className="space-y-1">
            {detail.references.map((ref) => (
              <li key={`${ref.type}-${ref.value}`} className="font-mono text-[12.5px] text-cabina-t1">
                {ref.type.toUpperCase()} {ref.value}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="grid gap-3 sm:grid-cols-2">
        <Field label={t("yms.form.carrier")} value={detail.carrier} />
        <Field label={t("yms.form.vehicleType")} value={detail.vehicle_type} />
        <Field label={t("yms.form.container")} value={detail.container_or_trailer} />
        <Field label={t("yms.form.plate")} value={detail.plate} />
        <Field label={t("yms.form.driverName")} value={detail.driver_name} />
        <Field label={t("yms.form.driverPhone")} value={detail.driver_phone} />
        <Field
          label={t("yms.form.receivingType")}
          value={
            detail.receiving_type
              ? detail.receiving_type === "return"
                ? t("yms.form.receivingReturn")
                : t("yms.form.receivingNormal")
              : null
          }
        />
        <Field
          label={t("yms.form.materialType")}
          value={
            detail.material_type
              ? detail.material_type === "cartons"
                ? t("yms.form.materialCartons")
                : t("yms.form.materialPallets")
              : null
          }
        />
        <Field
          label={t("yms.form.quantity")}
          value={quantity == null ? null : String(quantity)}
        />
      </section>

      {canEditDriver ? (
        <section>
          <DriverPlateForm detail={detail} />
        </section>
      ) : null}

      <section>
        <h3 className="mb-2 text-[13.5px] font-semibold text-cabina-t1">{t("yms.detail.emails")}</h3>
        <p className="text-[12.5px] text-cabina-t1">
          {detail.notify_emails.length ? detail.notify_emails.join(", ") : "—"}
        </p>
      </section>

      <section>
        <h3 className="mb-2 text-[13.5px] font-semibold text-cabina-t1">{t("yms.form.notes")}</h3>
        <p className="whitespace-pre-wrap text-[12.5px] text-cabina-t1">{detail.notes || "—"}</p>
      </section>

      {detail.schedule_history.length > 0 ? (
        <section>
          <h3 className="mb-2 text-[13.5px] font-semibold text-cabina-t1">{t("yms.detail.rescheduleHistory")}</h3>
          <ul className="space-y-2">
            {detail.schedule_history.map((item) => (
              <li key={item.occurred_at} className="rounded-lg border border-cabina-b1 bg-cabina-s2 px-3 py-2 text-[12.5px]">
                <p className="text-cabina-t1">
                  {formatSiteTime(item.previous_start, tz, locale)}–{formatSiteTime(item.previous_end, tz, locale)}
                  {" → "}
                  {formatSiteTime(item.new_start, tz, locale)}–{formatSiteTime(item.new_end, tz, locale)}
                </p>
                <p className="text-cabina-t2">
                  {item.reason_code ?? "—"} · {formatSiteDate(item.occurred_at, tz, locale)}{" "}
                  {formatSiteTime(item.occurred_at, tz, locale)}
                </p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function Field({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <div>
      <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">{label}</p>
      <p className="mt-0.5 text-[13px] text-cabina-t1">{value || "—"}</p>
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
  const query = useAppointment(number);
  const open = Boolean(number);

  return (
    <DetailPanel
      open={open}
      title={number ?? ""}
      titleMono
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
      presentation="overlay"
    >
      {query.isLoading && !query.isError ? <BlockSkeleton /> : null}
      {query.isError ? (
        <ErrorState
          title={t("yms.detail.loadError")}
          detail={t("yms.detail.loadError")}
          retryLabel={t("yms.retry")}
          onRetry={() => void query.refetch()}
        />
      ) : null}
      {!query.isError && query.data ? (
        <DetailBody detail={query.data} siteName={siteName} dockCodeById={dockCodeById} />
      ) : null}
      {!query.isLoading && !query.isError && !query.data && number ? (
        <p className="p-4 text-[13px] text-cabina-t2">{fillTemplate(t("yms.detail.notFound"), { number })}</p>
      ) : null}
    </DetailPanel>
  );
}

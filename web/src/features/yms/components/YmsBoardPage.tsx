"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Plus,
  Settings,
  Truck,
} from "lucide-react";
import { AppointmentDetailPanel } from "@/features/yms/components/AppointmentDetail";
import {
  DockTimeline,
  DockTimelineSkeleton,
  type TimelineScale,
} from "@/features/yms/components/DockTimeline";
import { YmsCatalogGate } from "@/features/yms/components/YmsCatalogGate";
import { useDockBoard, useDocks, useSites } from "@/features/yms/hooks/useYms";
import {
  fillTemplate,
  formatSiteDateLong,
  shiftSiteDay,
  todayInSiteZone,
} from "@/features/yms/model/format";
import { YmsApiError } from "@/features/yms/model/types";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { KpiCard, KpiCardSkeleton, cabinaFocus } from "@/shared/ui/kpi-card";
import { PageHeader } from "@/shared/ui/page-header";
import { SectionTitle } from "@/shared/ui/section-title";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { EmptyState, ErrorState } from "@/shared/ui/state-message";

export function YmsBoardPage() {
  const { t, locale } = useTranslation();
  const { hasFeature, user } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const apt = searchParams.get("apt");

  const sitesQuery = useSites();
  const sites = useMemo(() => sitesQuery.data ?? [], [sitesQuery.data]);
  const [siteId, setSiteId] = useState<number | null>(null);
  const [day, setDay] = useState<string | null>(null);
  const [scale, setScale] = useState<TimelineScale>("30");

  useEffect(() => {
    if (sites.length === 0) return;
    const fromQuery = searchParams.get("site_id");
    const preferred = fromQuery ? Number(fromQuery) : null;
    if (preferred != null && sites.some((site) => site.id === preferred)) {
      setSiteId(preferred);
      return;
    }
    if (siteId == null || !sites.some((site) => site.id === siteId)) {
      setSiteId(sites[0].id);
    }
  }, [sites, siteId, searchParams]);

  const selectedSite = sites.find((site) => site.id === siteId) ?? null;

  useEffect(() => {
    if (!selectedSite) return;
    setDay((current) => current ?? todayInSiteZone(selectedSite.timezone));
  }, [selectedSite]);

  const boardQuery = useDockBoard(siteId, day);
  const docksQuery = useDocks(siteId, Boolean(siteId) && user?.userType !== "client");

  const notConfigured =
    boardQuery.isError &&
    boardQuery.error instanceof YmsApiError &&
    boardQuery.error.status === 403 &&
    boardQuery.error.code === "yms_client_not_configured";

  const unavailable =
    boardQuery.isError &&
    boardQuery.error instanceof YmsApiError &&
    boardQuery.error.status === 503;

  const boardFailed = boardQuery.isError && !notConfigured && !unavailable;
  const board = boardFailed ? undefined : boardQuery.data;

  const canCreate = hasFeature("yms", "create_request", { write: true });
  const canConfigure = hasFeature("yms", "configure");

  const dockCodeById = useMemo(() => {
    const map = new Map<number, string>();
    for (const dock of docksQuery.data ?? []) map.set(dock.id, dock.code);
    for (const dock of board?.docks ?? []) map.set(dock.id, dock.code);
    return map;
  }, [board?.docks, docksQuery.data]);

  const statusLabels = {
    requested: t("yms.status.requested"),
    confirmed: t("yms.status.confirmed"),
    arrived: t("yms.status.arrived"),
    at_dock: t("yms.status.atDock"),
    completed: t("yms.status.completed"),
    no_show: t("yms.status.noShow"),
    cancelled: t("yms.status.cancelled"),
    rejected: t("yms.status.rejected"),
  };

  const liveLabels = {
    free: t("yms.live.free"),
    reserved: t("yms.live.reserved"),
    in_operation: t("yms.live.inOperation"),
    over_time: t("yms.live.overTime"),
    out_of_service: t("yms.live.outOfService"),
  };

  const directionLabels = {
    inbound: t("yms.direction.inbound"),
    outbound: t("yms.direction.outbound"),
    both: t("yms.direction.both"),
  };

  function setApt(number: string | null) {
    const params = new URLSearchParams(searchParams.toString());
    if (number) params.set("apt", number);
    else params.delete("apt");
    const query = params.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }

  const subtitle =
    selectedSite && day
      ? fillTemplate(t("yms.board.subtitle"), {
          date: formatSiteDateLong(`${day}T12:00:00Z`, selectedSite.timezone, locale),
          zone: "ET",
        })
      : t("yms.board.subtitleFallback");

  const badgeParts: string[] = [];
  if (board && board.kpis.late_count > 0) {
    badgeParts.push(fillTemplate(t("yms.board.lateBadge"), { n: board.kpis.late_count }));
  }
  if (board && board.kpis.over_time_count > 0) {
    badgeParts.push(fillTemplate(t("yms.board.overTimeBadge"), { n: board.kpis.over_time_count }));
  }

  const siteClosed = Boolean(board && (!board.window_start_utc || !board.window_end_utc));
  const hasDocks = Boolean(board && board.docks.length > 0);
  const noAppointments = Boolean(
    board && board.appointments.length === 0 && board.request_lane.length === 0,
  );
  const emptyLabel = board
    ? fillTemplate(t("yms.board.emptyTitle"), {
        date: board.date,
        site: selectedSite?.name ?? "",
      })
    : "";

  const timelineLabels = {
    requests: t("yms.board.requestsLane"),
    myAppointments: t("yms.board.myAppointments"),
    siteClosed: t("yms.board.siteClosed"),
    siteClosedReason: t("yms.board.siteClosedReason"),
    ramp: t("yms.board.ramp"),
    live: liveLabels,
    status: statusLabels,
    direction: directionLabels,
    blockAria: t("yms.board.blockAria"),
    next: t("yms.board.nextNumber"),
    minutes: t("yms.detail.minutes"),
    receiving: {
      normal: t("yms.form.receivingNormal"),
      return: t("yms.form.receivingReturn"),
    },
    material: {
      pallets: t("yms.form.materialPallets"),
      cartons: t("yms.form.materialCartons"),
    },
  };

  // Clic-para-agendar solo para personal con permiso de crear (nunca clientes).
  const scheduleAt =
    canCreate && user?.userType !== "client" && siteId != null
      ? ({ date, start }: { date: string; start: string }) =>
          router.push(
            `/platform/warehouse/yms/new?site_id=${siteId}&date=${date}&start=${encodeURIComponent(start)}`,
          )
      : undefined;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-cabina-t2">
        {t("yms.kicker")}
      </p>
      <PageHeader
        title={t("yms.title")}
        subtitle={subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {sites.length > 0 && sites.length <= 2 ? (
              <SegmentedControl
                label={t("yms.board.site")}
                value={String(siteId ?? "")}
                options={sites.map((site) => ({ id: String(site.id), label: site.name }))}
                onChange={(id) => setSiteId(Number(id))}
              />
            ) : sites.length > 2 ? (
              <select
                aria-label={t("yms.board.site")}
                value={siteId ?? ""}
                onChange={(event) => setSiteId(Number(event.target.value))}
                className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`}
              >
                {sites.map((site) => (
                  <option key={site.id} value={site.id}>
                    {site.name}
                  </option>
                ))}
              </select>
            ) : null}
            {day && selectedSite ? (
              <div className="inline-flex items-center gap-1 rounded-lg border border-cabina-b1 bg-cabina-s1 p-0.5">
                <button
                  type="button"
                  aria-label={t("yms.board.prevDay")}
                  className={`h-7 w-7 rounded-md text-cabina-t2 ${cabinaFocus}`}
                  onClick={() => setDay(shiftSiteDay(day, -1))}
                >
                  ‹
                </button>
                <span className="px-2 text-[12.5px] font-medium tabular-nums">
                  {day === todayInSiteZone(selectedSite.timezone)
                    ? fillTemplate(t("yms.board.todayLabel"), {
                        date: formatSiteDateLong(`${day}T12:00:00Z`, selectedSite.timezone, locale),
                      })
                    : formatSiteDateLong(`${day}T12:00:00Z`, selectedSite.timezone, locale)}
                </span>
                <button
                  type="button"
                  aria-label={t("yms.board.nextDay")}
                  className={`h-7 w-7 rounded-md text-cabina-t2 ${cabinaFocus}`}
                  onClick={() => setDay(shiftSiteDay(day, 1))}
                >
                  ›
                </button>
              </div>
            ) : null}
            <SegmentedControl
              label={t("yms.board.scale")}
              value={scale}
              options={[
                { id: "15", label: t("yms.board.scale15") },
                { id: "30", label: t("yms.board.scale30") },
                { id: "60", label: t("yms.board.scale60") },
              ]}
              onChange={(id) => setScale(id as TimelineScale)}
            />
            {canConfigure ? (
              <Link
                href={
                  siteId
                    ? `/platform/warehouse/yms/settings?site_id=${siteId}`
                    : "/platform/warehouse/yms/settings"
                }
              >
                <Button variant="secondary" icon={<Settings className="h-4 w-4" aria-hidden />}>
                  {t("yms.board.settings")}
                </Button>
              </Link>
            ) : null}
            {canCreate ? (
              <Link
                href={
                  day && siteId
                    ? `/platform/warehouse/yms/new?site_id=${siteId}&date=${day}`
                    : "/platform/warehouse/yms/new"
                }
              >
                <Button variant="primary" icon={<Plus className="h-4 w-4" aria-hidden />}>
                  {t("yms.board.newAppointment")}
                </Button>
              </Link>
            ) : null}
          </div>
        }
      />

      <YmsCatalogGate sites={sitesQuery} loadingFallback={<DockTimelineSkeleton />}>
      {notConfigured ? (
        <EmptyState title={t("yms.notConfiguredTitle")} detail={t("yms.notConfigured")} />
      ) : null}
      {unavailable ? (
        <EmptyState title={t("yms.unavailableTitle")} detail={t("yms.migrationsMissing")} />
      ) : null}

      {!notConfigured && !unavailable ? (
        <>
          {boardFailed ? (
            <ErrorState
              title={t("yms.board.loadError")}
              detail={t("yms.board.loadError")}
              retryLabel={t("yms.retry")}
              onRetry={() => void boardQuery.refetch()}
            />
          ) : null}

          {!boardFailed ? (
            <>
              <div className="mb-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                {boardQuery.isLoading && !board
                  ? Array.from({ length: 4 }).map((_, index) => <KpiCardSkeleton key={index} />)
                  : null}
                {board ? (
                  <>
                    <KpiCard
                      highlighted
                      label={t("yms.kpi.appointmentsToday")}
                      value={String(board.kpis.appointments_today)}
                      footnote={t("yms.kpi.appointmentsFoot")}
                      icon={CalendarDays}
                    />
                    <KpiCard
                      label={t("yms.kpi.pendingRequests")}
                      value={String(board.kpis.pending_requests)}
                      footnote={t("yms.kpi.pendingFoot")}
                      icon={ClipboardList}
                    />
                    <KpiCard
                      label={t("yms.kpi.atDockNow")}
                      value={String(board.kpis.at_dock_now)}
                      footnote={t("yms.kpi.atDockFoot")}
                      icon={Truck}
                    />
                    <KpiCard
                      label={t("yms.kpi.completedToday")}
                      value={String(board.kpis.completed_today)}
                      footnote={t("yms.kpi.completedFoot")}
                      icon={CheckCircle2}
                    />
                  </>
                ) : null}
              </div>

              <SectionTitle
                title={t("yms.board.scheduleTitle")}
                badge={badgeParts.length ? badgeParts.join(" · ") : undefined}
              />

              {boardQuery.isLoading && !board ? <DockTimelineSkeleton /> : null}

              {board && siteClosed ? (
                <DockTimeline
                  board={board}
                  locale={locale}
                  scale={scale}
                  labels={timelineLabels}
                  onOpen={setApt}
                />
              ) : null}

              {board && !siteClosed && noAppointments && !hasDocks ? (
                <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
                  <EmptyState title={emptyLabel} detail={t("yms.board.emptyDetail")} />
                  {canCreate ? (
                    <div className="flex justify-center pb-6">
                      <Link href={`/platform/warehouse/yms/new?site_id=${siteId}&date=${day}`}>
                        <Button variant="primary">{t("yms.board.newAppointment")}</Button>
                      </Link>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {board && !siteClosed && (hasDocks || !noAppointments) ? (
                <div className="space-y-3">
                  {noAppointments && hasDocks ? (
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-[13px] text-cabina-t2">{emptyLabel}</p>
                      {canCreate ? (
                        <Link href={`/platform/warehouse/yms/new?site_id=${siteId}&date=${day}`}>
                          <Button variant="primary">{t("yms.board.newAppointment")}</Button>
                        </Link>
                      ) : null}
                    </div>
                  ) : null}
                  <DockTimeline
                    board={board}
                    locale={locale}
                    scale={scale}
                    labels={timelineLabels}
                    onOpen={setApt}
                    onScheduleAt={scheduleAt}
                  />
                </div>
              ) : null}
            </>
          ) : null}
        </>
      ) : null}
      </YmsCatalogGate>

      <AppointmentDetailPanel
        number={apt}
        siteName={selectedSite?.name}
        dockCodeById={dockCodeById}
        onClose={() => setApt(null)}
      />
    </div>
  );
}

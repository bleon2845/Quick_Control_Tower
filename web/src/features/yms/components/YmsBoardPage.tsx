"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useIsMutating, useQueryClient } from "@tanstack/react-query";
import { Plus, Search, Settings } from "lucide-react";
import { AppointmentDetailPanel } from "@/features/yms/components/AppointmentDetail";
import { DockTimeline, type TimelineScale } from "@/features/yms/components/DockTimeline";
import { YmsCatalogGate } from "@/features/yms/components/YmsCatalogGate";
import { useDockBoard, useDocks, useSites } from "@/features/yms/hooks/useYms";
import { getDockBoard } from "@/features/yms/api/yms";
import { boardKpis } from "@/features/yms/model/dock-tile";
import {
  fillTemplate,
  formatSiteDateLong,
  shiftSiteDay,
  todayInSiteZone,
} from "@/features/yms/model/format";
import { normalizeAppointmentNumber } from "@/features/yms/model/normalize-appointment-number";
import { YmsApiError } from "@/features/yms/model/types";
import { ymsKeys } from "@/features/yms/query-keys";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useDelayedLoading } from "@/shared/hooks/use-delayed-loading";
import { Button } from "@/shared/ui/button";
import { TextField } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { PageHeader } from "@/shared/ui/page-header";
import { PageLoader } from "@/shared/ui/page-loader";
import { QLoader } from "@/shared/ui/q-loader";
import { RefreshBar } from "@/shared/ui/refresh-bar";
import { SectionTitle } from "@/shared/ui/section-title";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { EmptyState, ErrorState } from "@/shared/ui/state-message";

function siteIdFromParam(value: string | null): number | null {
  if (!value) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

export function YmsBoardPage() {
  const { t, locale } = useTranslation();
  const { hasFeature, user } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const apt = searchParams.get("apt");
  const urlSiteId = siteIdFromParam(searchParams.get("site_id"));
  const urlDay = searchParams.get("date");

  const sitesQuery = useSites();
  const sites = useMemo(() => sitesQuery.data ?? [], [sitesQuery.data]);
  const [siteId, setSiteId] = useState<number | null>(urlSiteId);
  const [day, setDay] = useState<string | null>(urlDay);
  const [scale, setScale] = useState<TimelineScale>("30");
  const [aptSearch, setAptSearch] = useState("");
  const [aptSearchError, setAptSearchError] = useState<string | null>(null);

  useEffect(() => {
    if (sites.length === 0) return;
    const preferred = urlSiteId;
    if (preferred != null && sites.some((site) => site.id === preferred)) {
      setSiteId(preferred);
      return;
    }
    if (siteId == null || !sites.some((site) => site.id === siteId)) {
      setSiteId(sites[0].id);
    }
  }, [sites, siteId, urlSiteId]);

  const selectedSite = sites.find((site) => site.id === siteId) ?? null;
  // Con site_id en la URL se pide el tablero en paralelo a la lista de sitios.
  const boardSiteId = siteId ?? urlSiteId;

  useEffect(() => {
    if (urlDay) {
      setDay(urlDay);
      return;
    }
    if (!selectedSite) return;
    setDay((current) => current ?? todayInSiteZone(selectedSite.timezone));
  }, [selectedSite, urlDay]);

  const boardQuery = useDockBoard(boardSiteId, day);
  const docksQuery = useDocks(boardSiteId, Boolean(boardSiteId) && user?.userType !== "client");
  const actionMutationCount = useIsMutating({
    mutationKey: [...ymsKeys.all, "action"],
  });
  const [actionRefreshPending, setActionRefreshPending] = useState(false);

  useEffect(() => {
    if (actionMutationCount > 0) {
      setActionRefreshPending(true);
    } else if (!boardQuery.isFetching) {
      setActionRefreshPending(false);
    }
  }, [actionMutationCount, boardQuery.isFetching]);

  useEffect(() => {
    if (boardSiteId == null || !day) return;
    const adjacent = [shiftSiteDay(day, -1), shiftSiteDay(day, 1)];
    for (const adjacentDay of adjacent) {
      void queryClient.prefetchQuery({
        queryKey: ymsKeys.board(boardSiteId, adjacentDay),
        queryFn: ({ signal }) => getDockBoard(boardSiteId, adjacentDay, signal),
        staleTime: 15_000,
      });
    }
  }, [boardSiteId, day, queryClient]);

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
  const initialLoading = boardQuery.isLoading && !board;
  const actionRefreshing =
    actionMutationCount > 0 || (actionRefreshPending && boardQuery.isFetching);
  const softRefreshing =
    Boolean(board) &&
    boardQuery.isFetching &&
    !boardQuery.isLoading &&
    !actionRefreshing;
  const showInitialLoader = useDelayedLoading(initialLoading);
  const showRefresh = useDelayedLoading(softRefreshing);
  const dimContext = showRefresh && boardQuery.isPlaceholderData;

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

  function submitAptSearch(event: FormEvent) {
    event.preventDefault();
    const yearSource =
      day ??
      (selectedSite ? todayInSiteZone(selectedSite.timezone) : null);
    if (!yearSource) {
      setAptSearchError(t("yms.board.searchInvalid"));
      return;
    }
    const siteYear = Number(yearSource.slice(0, 4));
    const normalized = normalizeAppointmentNumber(aptSearch, siteYear);
    if (!normalized) {
      setAptSearchError(t("yms.board.searchInvalid"));
      return;
    }
    setAptSearchError(null);
    setAptSearch(normalized);
    setApt(normalized);
  }

  const isStaff = user?.userType !== "client";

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
  const noAppointments = Boolean(board && board.appointments.length === 0);
  const orphanRequests =
    board && user?.userType !== "client" ? board.request_lane : [];
  const emptyLabel = board
    ? fillTemplate(t("yms.board.emptyTitle"), {
        date: board.date,
        site: selectedSite?.name ?? "",
      })
    : "";

  const timelineLabels = {
    myAppointments: t("yms.board.myAppointments"),
    siteClosed: t("yms.board.siteClosed"),
    siteClosedReason: t("yms.board.siteClosedReason"),
    ramp: t("yms.board.ramp"),
    dockWord: t("yms.board.dockWord"),
    live: liveLabels,
    status: statusLabels,
    direction: directionLabels,
    blockAria: t("yms.board.blockAria"),
    next: t("yms.board.nextNumber"),
    nextPrefix: t("yms.board.nextPrefix"),
    minutes: t("yms.detail.minutes"),
    overMinutes: t("yms.board.overMinutes"),
    plateLabel: t("yms.board.plateLabel"),
    receiving: {
      normal: t("yms.form.receivingNormal"),
      return: t("yms.form.receivingReturn"),
    },
    material: {
      pallets: t("yms.form.materialPallets"),
      cartons: t("yms.form.materialCartons"),
    },
    dockLegendTitle: t("yms.board.dockLegendTitle"),
    apptLegendTitle: t("yms.board.apptLegendTitle"),
    apptLegend: {
      requested: t("yms.board.apptLegend.requested"),
      confirmed: t("yms.board.apptLegend.confirmed"),
      arrived: t("yms.board.apptLegend.arrived"),
      at_dock: t("yms.board.apptLegend.atDock"),
      completed: t("yms.board.apptLegend.completed"),
      cancelled: t("yms.board.apptLegend.cancelled"),
    },
  };

  const kpiView = board ? boardKpis(board) : null;

  // Clic-para-agendar solo para personal con permiso de crear (nunca clientes).
  const scheduleAt =
    canCreate && user?.userType !== "client" && boardSiteId != null
      ? ({ date, start }: { date: string; start: string }) =>
          router.push(
            `/platform/warehouse/yms/new?site_id=${boardSiteId}&date=${date}&start=${encodeURIComponent(start)}`,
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
            {isStaff ? (
              <form
                onSubmit={submitAptSearch}
                className="relative flex shrink-0 items-center gap-0"
              >
                <label className="sr-only" htmlFor="yms-board-apt-search">
                  {t("yms.board.searchLabel")}
                </label>
                <TextField
                  id="yms-board-apt-search"
                  value={aptSearch}
                  placeholder={t("yms.board.searchPlaceholder")}
                  onChange={(event) => {
                    setAptSearch(event.target.value);
                    if (aptSearchError) setAptSearchError(null);
                  }}
                  className="!h-8 w-[180px] !rounded-l-lg !rounded-r-none border-r-0 font-mono"
                  aria-invalid={Boolean(aptSearchError) || undefined}
                />
                <Button
                  type="submit"
                  variant="secondary"
                  icon={<Search className="h-4 w-4" aria-hidden />}
                  className="!h-8 !rounded-l-none !rounded-r-lg border-l-0"
                >
                  {t("yms.board.searchSubmit")}
                </Button>
                {aptSearchError ? (
                  <span
                    className="absolute left-0 top-full z-10 mt-0.5 whitespace-nowrap text-[11px] text-cabina-neg"
                    role="alert"
                  >
                    {aptSearchError}
                  </span>
                ) : null}
              </form>
            ) : null}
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
                  day && boardSiteId
                    ? `/platform/warehouse/yms/new?site_id=${boardSiteId}&date=${day}`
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

      <YmsCatalogGate sites={sitesQuery}>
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

          {!boardFailed && showInitialLoader ? <PageLoader module="Yard & Docks" /> : null}

          {!boardFailed && !showInitialLoader && !initialLoading ? (
            <div className="relative" aria-busy={actionRefreshing || undefined}>
              <RefreshBar active={showRefresh} />
              {actionRefreshing ? (
                <div className="absolute inset-0 z-20 flex cursor-wait items-center justify-center">
                  <QLoader size="md" label={t("yms.board.updatingBoard")} />
                </div>
              ) : null}
              <div className={actionRefreshing ? "opacity-40" : dimContext ? "opacity-60" : undefined}>
              {kpiView ? (
                <div className="mb-3 space-y-3">
                  <div>
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-cabina-t3">
                      {t("yms.kpi.docksSummary")}
                    </p>
                    <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
                      <div className="grid grid-cols-2 md:grid-cols-4">
                        {(
                          [
                            {
                              key: "free",
                              label: t("yms.kpi.freeDocks"),
                              value: String(kpiView.free),
                              swatch: "bg-[var(--wash-pos)]",
                            },
                            {
                              key: "reserved",
                              label: t("yms.kpi.reservedDocks"),
                              value: String(kpiView.reserved),
                              swatch: "bg-cabina-y-soft",
                            },
                            {
                              key: "dock",
                              label: t("yms.kpi.atDockNow"),
                              value: String(kpiView.atDock),
                              swatch: "bg-cabina-neg",
                            },
                            {
                              key: "occ",
                              label: t("yms.kpi.occupancy"),
                              value: `${kpiView.occupancyPct}%`,
                            },
                          ] as const
                        ).map((cell) => (
                          <div
                            key={cell.key}
                            className="border-b border-r border-cabina-b1 px-3 py-3 last:border-r-0 md:border-b-0"
                          >
                            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.04em] text-cabina-t3">
                              {"swatch" in cell && cell.swatch ? (
                                <span className={`h-2 w-2 rounded-sm ${cell.swatch}`} aria-hidden />
                              ) : null}
                              <span>{cell.label}</span>
                            </p>
                            <p className="mt-1 text-[22px] font-bold tabular-nums text-cabina-t1">
                              {cell.value}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                  <div>
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-cabina-t3">
                      {t("yms.kpi.appointmentsSummary")}
                    </p>
                    <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
                      <div className="grid grid-cols-2 md:grid-cols-4">
                        {(
                          [
                            {
                              key: "appointments",
                              label: t("yms.kpi.appointmentsToday"),
                              value: String(kpiView.appointmentsToday),
                              highlight: true,
                            },
                            {
                              key: "pending",
                              label: t("yms.kpi.pendingRequests"),
                              value: String(kpiView.pendingRequests),
                            },
                            {
                              key: "yard",
                              label: t("yms.kpi.inYard"),
                              value: String(kpiView.inYard),
                            },
                            {
                              key: "done",
                              label: t("yms.kpi.completedToday"),
                              value: String(kpiView.completed),
                            },
                          ] as const
                        ).map((cell) => (
                          <div
                            key={cell.key}
                            className={`border-b border-r border-cabina-b1 px-3 py-3 last:border-r-0 md:border-b-0 ${
                              "highlight" in cell && cell.highlight ? "bg-th-bg" : ""
                            }`}
                          >
                            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.04em] text-cabina-t3">
                              <span
                                className={
                                  "highlight" in cell && cell.highlight
                                    ? "text-th-tx opacity-70"
                                    : ""
                                }
                              >
                                {cell.label}
                              </span>
                            </p>
                            <p
                              className={`mt-1 text-[22px] font-bold tabular-nums ${
                                "highlight" in cell && cell.highlight
                                  ? "text-cabina-y"
                                  : "text-cabina-t1"
                              }`}
                            >
                              {cell.value}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              ) : null}

              {orphanRequests.length > 0 ? (
                <div className="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-cabina-y bg-cabina-y-soft px-3 py-2">
                  <p className="mr-auto text-[12.5px] font-semibold text-cabina-y-ink">
                    {fillTemplate(t("yms.board.orphanRequests"), {
                      n: orphanRequests.length,
                    })}
                  </p>
                  {orphanRequests.map((appointment) => (
                    <button
                      key={appointment.number}
                      type="button"
                      className={`rounded-md border border-cabina-b2 bg-cabina-s1 px-2 py-1 font-mono text-[11px] font-semibold text-cabina-t1 ${cabinaFocus}`}
                      onClick={() => setApt(appointment.number)}
                    >
                      {appointment.number}
                    </button>
                  ))}
                </div>
              ) : null}

              <SectionTitle
                title={t("yms.board.scheduleTitle")}
                badge={badgeParts.length ? badgeParts.join(" · ") : undefined}
              />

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
                </div>
              ) : null}

              {board && !siteClosed && (hasDocks || !noAppointments) ? (
                <div className="space-y-3">
                  {noAppointments && hasDocks ? (
                    <p className="text-[13px] text-cabina-t2">{emptyLabel}</p>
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
              </div>
            </div>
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

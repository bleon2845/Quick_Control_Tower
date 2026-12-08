"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Settings } from "lucide-react";
import { YmsCatalogGate } from "@/features/yms/components/YmsCatalogGate";
import { useSites } from "@/features/yms/hooks/useYms";
import { useSettingsMutations, useSiteSettings, useUsHolidayPreview } from "@/features/yms/hooks/useYmsSettings";
import { YmsApiError } from "@/features/yms/model/types";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useDelayedLoading } from "@/shared/hooks/use-delayed-loading";
import { Button } from "@/shared/ui/button";
import { Field, TextField } from "@/shared/ui/field";
import { Modal } from "@/shared/ui/modal";
import { PageHeader } from "@/shared/ui/page-header";
import { PageLoader } from "@/shared/ui/page-loader";
import { SectionTitle } from "@/shared/ui/section-title";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { EmptyState, ErrorState } from "@/shared/ui/state-message";

const TIME_OPTIONS = Array.from({ length: 24 * 4 }, (_, index) => {
  const hour = Math.floor(index / 4);
  const minute = (index % 4) * 15;
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
});

type DayDraft = {
  weekday: number;
  is_working: boolean;
  opens_at: string;
  closes_at: string;
};

function formatLastChange(
  change: { actor_ref: string; occurred_at: string } | null | undefined,
  locale: string,
  empty: string,
  template: (vars: { user: string; date: string }) => string,
): string {
  if (!change) return empty;
  const date = new Intl.DateTimeFormat(locale, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(change.occurred_at));
  return template({ user: change.actor_ref, date });
}

export function YmsSettingsPage() {
  const { t, locale } = useTranslation();
  const { hasFeature } = useAuth();
  const searchParams = useSearchParams();
  const canRead = hasFeature("yms", "configure");
  const canWrite = hasFeature("yms", "configure", { write: true });

  const sitesQuery = useSites();
  const sites = useMemo(() => sitesQuery.data ?? [], [sitesQuery.data]);
  const [siteId, setSiteId] = useState<number | null>(
    searchParams.get("site_id") ? Number(searchParams.get("site_id")) : null,
  );

  useEffect(() => {
    if (sites.length === 0) return;
    if (siteId == null || !sites.some((site) => site.id === siteId)) setSiteId(sites[0].id);
  }, [sites, siteId]);

  const settingsQuery = useSiteSettings(canRead ? siteId : null);
  const settings = settingsQuery.data;
  const showSettingsLoader = useDelayedLoading(settingsQuery.isLoading && !settings);
  const mutations = useSettingsMutations(siteId);

  const [days, setDays] = useState<DayDraft[]>([]);
  const [late, setLate] = useState(15);
  const [noShow, setNoShow] = useState(30);
  const [minAppointment, setMinAppointment] = useState(30);
  const [durationStep, setDurationStep] = useState(30);
  const [closureDate, setClosureDate] = useState("");
  const [closureReason, setClosureReason] = useState("");
  const [holidayYear, setHolidayYear] = useState(new Date().getFullYear());
  const [holidaySelected, setHolidaySelected] = useState<string[]>([]);
  const [showHolidayPreview, setShowHolidayPreview] = useState(false);
  const [newDock, setNewDock] = useState({
    code: "",
    name: "",
    kind: "dock",
    direction: "both",
    sort_order: 0,
  });
  const [sectionError, setSectionError] = useState<string | null>(null);
  const [conflictNumbers, setConflictNumbers] = useState<string[]>([]);
  const [pendingConfirm, setPendingConfirm] = useState<null | (() => Promise<void>)>(null);
  const [closureToRemove, setClosureToRemove] = useState<number | null>(null);

  const holidayPreview = useUsHolidayPreview(siteId, holidayYear, showHolidayPreview);

  useEffect(() => {
    if (!settings) return;
    const byWeekday = new Map(settings.windows.map((row) => [row.weekday, row]));
    setDays(
      Array.from({ length: 7 }, (_, weekday) => {
        const row = byWeekday.get(weekday);
        return {
          weekday,
          is_working: Boolean(row),
          opens_at: row?.opens_at?.slice(0, 5) ?? "08:00",
          closes_at: row?.closes_at?.slice(0, 5) ?? "15:00",
        };
      }),
    );
    setLate(settings.late_tolerance_minutes);
    setNoShow(settings.no_show_after_minutes);
    setMinAppointment(settings.min_appointment_minutes ?? 30);
    setDurationStep(settings.duration_step_minutes ?? 30);
  }, [settings]);

  useEffect(() => {
    if (!holidayPreview.data) return;
    setHolidaySelected(
      holidayPreview.data
        .filter((row) => !row.already_exists && !row.is_past)
        .map((row) => row.observed_on),
    );
  }, [holidayPreview.data]);

  const weekdayLabels = [
    t("yms.settings.weekday0"),
    t("yms.settings.weekday1"),
    t("yms.settings.weekday2"),
    t("yms.settings.weekday3"),
    t("yms.settings.weekday4"),
    t("yms.settings.weekday5"),
    t("yms.settings.weekday6"),
  ];

  async function runSave(
    action: (confirm: boolean) => Promise<void>,
    confirm = false,
  ) {
    setSectionError(null);
    setConflictNumbers([]);
    if (!confirm) setPendingConfirm(null);
    try {
      await action(confirm);
      setPendingConfirm(null);
    } catch (error) {
      if (error instanceof YmsApiError) {
        if (error.code === "active_appointments" && error.numbers.length) {
          setConflictNumbers(error.numbers);
          setPendingConfirm(() => async () => {
            await runSave(action, true);
          });
          setSectionError(t("yms.settings.conflictHint"));
          return;
        }
        setSectionError(error.detail);
        return;
      }
      setSectionError(t("yms.settings.saveError"));
    }
  }

  if (!canRead) {
    return (
      <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5">
        <EmptyState title={t("yms.settings.noPermissionTitle")} detail={t("yms.settings.noPermission")} />
      </div>
    );
  }

  const expected = settings?.updated_at;
  const last = (section: string) =>
    formatLastChange(
      settings?.last_changes?.[section],
      locale,
      t("yms.settings.neverChanged"),
      ({ user, date }) => t("yms.settings.lastChange").replace("{user}", user).replace("{date}", date),
    );

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-cabina-t2">
        {t("yms.kicker")}
      </p>
      <PageHeader
        title={t("yms.settings.title")}
        subtitle={t("yms.settings.subtitle")}
        actions={
          <Link href={`/platform/warehouse/yms${siteId ? `?site_id=${siteId}` : ""}`}>
            <Button variant="secondary">{t("yms.settings.back")}</Button>
          </Link>
        }
      />

      <div className="mt-4 flex flex-wrap items-center gap-3">
        {sites.length > 0 && sites.length <= 2 ? (
          <SegmentedControl
            label={t("yms.settings.site")}
            value={siteId != null ? String(siteId) : ""}
            onChange={(value) => setSiteId(Number(value))}
            options={sites.map((site) => ({ id: String(site.id), label: site.name }))}
          />
        ) : sites.length > 2 ? (
          <select
            value={siteId ?? ""}
            onChange={(event) => setSiteId(Number(event.target.value))}
            className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`}
            aria-label={t("yms.settings.site")}
          >
            {sites.map((site) => (
              <option key={site.id} value={site.id}>
                {site.name}
              </option>
            ))}
          </select>
        ) : null}
      </div>

      <YmsCatalogGate sites={sitesQuery}>
      {settingsQuery.isError ? (
        <div className="mt-6">
          <ErrorState
            title={t("yms.settings.loadError")}
            detail={settingsQuery.error instanceof Error ? settingsQuery.error.message : t("yms.settings.loadError")}
            retryLabel={t("yms.retry")}
            onRetry={() => void settingsQuery.refetch()}
          />
        </div>
      ) : null}

      {showSettingsLoader ? <PageLoader module="Yard & Docks" /> : null}

      {sectionError ? (
        <div className="mt-4 rounded-xl border border-cabina-neg bg-cabina-s1 px-4 py-3 text-[13px] text-cabina-neg">
          <p>{sectionError}</p>
          {conflictNumbers.length ? (
            <ul className="mt-2 list-disc pl-5 font-mono text-[12px]">
              {conflictNumbers.map((number) => (
                <li key={number}>{number}</li>
              ))}
            </ul>
          ) : null}
          {pendingConfirm ? (
            <div className="mt-3">
              <Button
                variant="primary"
                onClick={() => {
                  const next = pendingConfirm;
                  void next();
                }}
              >
                {t("yms.settings.confirmSave")}
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}

      {settings && expected && !showSettingsLoader ? (
        <div className="mt-8 space-y-10">
          <section>
            <SectionTitle title={t("yms.settings.hoursTitle")} />
            <p className="mb-3 text-[12px] text-cabina-t2">{last("weekly_hours")}</p>
            <div className="space-y-2 rounded-xl border border-cabina-b1 bg-cabina-s1 p-3 shadow-card">
              {days.map((day) => (
                <div key={day.weekday} className="grid grid-cols-[140px_90px_1fr_1fr] items-center gap-2">
                  <span className="text-[13px] font-medium">{weekdayLabels[day.weekday]}</span>
                  <label className="flex items-center gap-2 text-[12px] text-cabina-t2">
                    <input
                      type="checkbox"
                      checked={day.is_working}
                      disabled={!canWrite}
                      onChange={(event) =>
                        setDays((prev) =>
                          prev.map((row) =>
                            row.weekday === day.weekday
                              ? { ...row, is_working: event.target.checked }
                              : row,
                          ),
                        )
                      }
                    />
                    {t("yms.settings.working")}
                  </label>
                  <select
                    value={day.opens_at}
                    disabled={!canWrite || !day.is_working}
                    onChange={(event) =>
                      setDays((prev) =>
                        prev.map((row) =>
                          row.weekday === day.weekday ? { ...row, opens_at: event.target.value } : row,
                        ),
                      )
                    }
                    className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] ${cabinaFocus}`}
                  >
                    {TIME_OPTIONS.map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                  <select
                    value={day.closes_at}
                    disabled={!canWrite || !day.is_working}
                    onChange={(event) =>
                      setDays((prev) =>
                        prev.map((row) =>
                          row.weekday === day.weekday ? { ...row, closes_at: event.target.value } : row,
                        ),
                      )
                    }
                    className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] ${cabinaFocus}`}
                  >
                    {TIME_OPTIONS.map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
              {canWrite ? (
                <div className="pt-2">
                  <Button
                    variant="primary"
                    busy={mutations.weeklyHours.isPending}
                    onClick={() =>
                      void runSave(async (confirm) => {
                        await mutations.weeklyHours.mutateAsync({
                          days: days.map((day) => ({
                            weekday: day.weekday,
                            is_working: day.is_working,
                            opens_at: day.is_working ? day.opens_at : null,
                            closes_at: day.is_working ? day.closes_at : null,
                          })),
                          expected_updated_at: expected,
                          confirm,
                        });
                      })
                    }
                  >
                    {mutations.weeklyHours.isPending ? t("common.saving") : t("yms.settings.saveHours")}
                  </Button>
                </div>
              ) : null}
            </div>
          </section>

          <section>
            <SectionTitle title={t("yms.settings.tolerancesTitle")} />
            <p className="mb-3 text-[12px] text-cabina-t2">{last("tolerances")}</p>
            <div className="grid max-w-xl gap-3 rounded-xl border border-cabina-b1 bg-cabina-s1 p-3 shadow-card sm:grid-cols-2">
              <Field id="yms-late" label={t("yms.settings.lateTolerance")}>
                <TextField
                  id="yms-late"
                  type="number"
                  min={0}
                  value={String(late)}
                  disabled={!canWrite}
                  onChange={(event) => setLate(Number(event.target.value))}
                />
              </Field>
              <Field id="yms-noshow" label={t("yms.settings.noShowAfter")}>
                <TextField
                  id="yms-noshow"
                  type="number"
                  min={0}
                  value={String(noShow)}
                  disabled={!canWrite}
                  onChange={(event) => setNoShow(Number(event.target.value))}
                />
              </Field>
              <Field id="yms-min-appointment" label={t("yms.settings.minAppointment")}>
                <TextField
                  id="yms-min-appointment"
                  type="number"
                  min={15}
                  value={String(minAppointment)}
                  disabled={!canWrite}
                  onChange={(event) => setMinAppointment(Number(event.target.value))}
                />
              </Field>
              <Field id="yms-duration-step" label={t("yms.settings.durationStep")}>
                <TextField
                  id="yms-duration-step"
                  type="number"
                  min={15}
                  value={String(durationStep)}
                  disabled={!canWrite}
                  onChange={(event) => setDurationStep(Number(event.target.value))}
                />
              </Field>
              {canWrite ? (
                <div className="sm:col-span-2">
                  <Button
                    variant="primary"
                    busy={mutations.tolerances.isPending}
                    onClick={() =>
                      void runSave(async () => {
                        await mutations.tolerances.mutateAsync({
                          late_tolerance_minutes: late,
                          no_show_after_minutes: noShow,
                          min_appointment_minutes: minAppointment,
                          duration_step_minutes: durationStep,
                          expected_updated_at: expected,
                        });
                      })
                    }
                  >
                    {mutations.tolerances.isPending ? t("common.saving") : t("yms.settings.saveTolerances")}
                  </Button>
                </div>
              ) : null}
            </div>
          </section>

          <section>
            <SectionTitle title={t("yms.settings.closuresTitle")} />
            <p className="mb-3 text-[12px] text-cabina-t2">{last("closures")}</p>
            <div className="space-y-4 rounded-xl border border-cabina-b1 bg-cabina-s1 p-3 shadow-card">
              {settings.closures.length === 0 ? (
                <p className="text-[13px] text-cabina-t2">{t("yms.settings.noClosures")}</p>
              ) : (
                <ul className="divide-y divide-cabina-b1">
                  {settings.closures.map((row) => (
                    <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-[13px]">
                      <div>
                        <span className="font-mono font-semibold">{row.closed_on}</span>
                        <span className="mx-2 text-cabina-t2">·</span>
                        <span>{row.reason}</span>
                        <span className="ml-2 text-[11px] uppercase text-cabina-t3">
                          {row.source === "us_holiday"
                            ? t("yms.settings.sourceUsHoliday")
                            : t("yms.settings.sourceManual")}
                        </span>
                        {row.created_by ? (
                          <span className="ml-2 text-[11px] text-cabina-t3">{row.created_by}</span>
                        ) : null}
                      </div>
                      {canWrite ? (
                        <Button variant="secondary" onClick={() => setClosureToRemove(row.id)}>
                          {t("yms.settings.removeClosure")}
                        </Button>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}

              {canWrite ? (
                <div className="grid gap-2 sm:grid-cols-[160px_1fr_auto]">
                  <TextField
                    id="closure-date"
                    type="date"
                    value={closureDate}
                    onChange={(event) => setClosureDate(event.target.value)}
                    aria-label={t("yms.settings.closureDate")}
                  />
                  <TextField
                    id="closure-reason"
                    value={closureReason}
                    onChange={(event) => setClosureReason(event.target.value)}
                    placeholder={t("yms.settings.closureReason")}
                  />
                  <Button
                    variant="secondary"
                    onClick={() =>
                      void runSave(async (confirm) => {
                        await mutations.addClosure.mutateAsync({
                          closed_on: closureDate,
                          reason: closureReason,
                          expected_updated_at: expected,
                          confirm,
                        });
                        setClosureDate("");
                        setClosureReason("");
                      })
                    }
                  >
                    {t("yms.settings.addClosure")}
                  </Button>
                </div>
              ) : null}

              {canWrite ? (
                <div className="border-t border-cabina-b1 pt-3">
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <Field id="holiday-year" label={t("yms.settings.holidayYear")}>
                      <TextField
                        id="holiday-year"
                        type="number"
                        value={String(holidayYear)}
                        onChange={(event) => setHolidayYear(Number(event.target.value))}
                      />
                    </Field>
                    <Button variant="secondary" onClick={() => setShowHolidayPreview(true)}>
                      {t("yms.settings.importUsHolidays")}
                    </Button>
                  </div>
                  {showHolidayPreview && holidayPreview.data ? (
                    <div className="space-y-2">
                      {holidayPreview.data.map((row) => {
                        const disabled = row.already_exists || row.is_past;
                        return (
                          <label key={row.observed_on} className="flex items-center gap-2 text-[13px]">
                            <input
                              type="checkbox"
                              disabled={disabled}
                              checked={!disabled && holidaySelected.includes(row.observed_on)}
                              onChange={(event) => {
                                setHolidaySelected((prev) =>
                                  event.target.checked
                                    ? [...prev, row.observed_on]
                                    : prev.filter((day) => day !== row.observed_on),
                                );
                              }}
                            />
                            <span className="font-mono">{row.observed_on}</span>
                            <span>{row.name}</span>
                            {row.already_exists ? (
                              <span className="text-[11px] text-cabina-t3">{t("yms.settings.alreadyExists")}</span>
                            ) : null}
                            {row.is_past ? (
                              <span className="text-[11px] text-cabina-t3">{t("yms.settings.pastHoliday")}</span>
                            ) : null}
                          </label>
                        );
                      })}
                      <Button
                        variant="primary"
                        onClick={() =>
                          void runSave(async (confirm) => {
                            await mutations.importHolidays.mutateAsync({
                              year: holidayYear,
                              dates: holidaySelected,
                              expected_updated_at: expected,
                              confirm,
                            });
                            setShowHolidayPreview(false);
                            setHolidaySelected([]);
                          })
                        }
                      >
                        {t("yms.settings.addSelectedHolidays")}
                      </Button>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          </section>

          <section>
            <SectionTitle title={t("yms.settings.docksTitle")} />
            <p className="mb-3 text-[12px] text-cabina-t2">{last("docks")}</p>
            <div className="overflow-x-auto rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
              <table className="min-w-full text-left text-[13px]">
                <thead className="border-b border-cabina-y bg-cabina-ink text-[11px] uppercase tracking-wide text-[#E6E8EB]">
                  <tr>
                    <th className="px-3 py-2">{t("yms.settings.dockCode")}</th>
                    <th className="px-3 py-2">{t("yms.settings.dockName")}</th>
                    <th className="px-3 py-2">{t("yms.settings.dockKind")}</th>
                    <th className="px-3 py-2">{t("yms.settings.dockDirection")}</th>
                    <th className="px-3 py-2">{t("yms.settings.dockActive")}</th>
                    <th className="px-3 py-2">{t("yms.settings.dockNote")}</th>
                    <th className="px-3 py-2">{t("yms.settings.dockOrder")}</th>
                    <th className="px-3 py-2" />
                  </tr>
                </thead>
                <tbody>
                  {settings.docks.map((dock) => (
                    <DockRowEditor
                      key={dock.id}
                      dock={dock}
                      canWrite={canWrite}
                      labels={{
                        dock: t("yms.settings.kindDock"),
                        ramp: t("yms.settings.kindRamp"),
                        save: t("yms.settings.saveDock"),
                        saving: t("common.saving"),
                      }}
                      saving={
                        mutations.updateDock.isPending &&
                        mutations.updateDock.variables?.dockId === dock.id
                      }
                      onSave={(body) =>
                        void runSave(async (confirm) => {
                          await mutations.updateDock.mutateAsync({
                            dockId: dock.id,
                            body: { ...body, expected_updated_at: expected, confirm },
                          });
                        })
                      }
                    />
                  ))}
                </tbody>
              </table>
            </div>
            {canWrite ? (
              <div className="mt-3 grid gap-2 rounded-xl border border-cabina-b1 bg-cabina-s1 p-3 shadow-card sm:grid-cols-5">
                <TextField
                  value={newDock.code}
                  onChange={(event) => setNewDock((prev) => ({ ...prev, code: event.target.value }))}
                  placeholder={t("yms.settings.dockCode")}
                />
                <TextField
                  value={newDock.name}
                  onChange={(event) => setNewDock((prev) => ({ ...prev, name: event.target.value }))}
                  placeholder={t("yms.settings.dockName")}
                />
                <select
                  value={newDock.kind}
                  onChange={(event) => setNewDock((prev) => ({ ...prev, kind: event.target.value }))}
                  className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] ${cabinaFocus}`}
                >
                  <option value="dock">{t("yms.settings.kindDock")}</option>
                  <option value="ramp">{t("yms.settings.kindRamp")}</option>
                </select>
                <select
                  value={newDock.direction}
                  onChange={(event) => setNewDock((prev) => ({ ...prev, direction: event.target.value }))}
                  className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] ${cabinaFocus}`}
                >
                  <option value="inbound">{t("yms.direction.inbound")}</option>
                  <option value="outbound">{t("yms.direction.outbound")}</option>
                  <option value="both">{t("yms.direction.both")}</option>
                </select>
                <Button
                  variant="primary"
                  onClick={() =>
                    void runSave(async () => {
                      await mutations.createDock.mutateAsync({
                        ...newDock,
                        expected_updated_at: expected,
                      });
                      setNewDock({ code: "", name: "", kind: "dock", direction: "both", sort_order: 0 });
                    })
                  }
                >
                  {t("yms.settings.addDock")}
                </Button>
              </div>
            ) : null}
          </section>
        </div>
      ) : null}
      </YmsCatalogGate>

      <div className="mt-8 flex items-center gap-2 text-[12px] text-cabina-t3">
        <Settings className="h-3.5 w-3.5" aria-hidden />
        {t("yms.settings.timezoneNote").replace("{tz}", settings?.site_timezone ?? "America/New_York")}
      </div>

      <Modal
        open={closureToRemove != null}
        title={t("yms.settings.removeClosureTitle")}
        closeLabel={t("yms.settings.close")}
        onClose={() => setClosureToRemove(null)}
      >
        <p className="text-[13px] text-cabina-t2">{t("yms.settings.removeClosureConfirm")}</p>
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setClosureToRemove(null)}>
            {t("yms.settings.cancel")}
          </Button>
          <Button
            variant="primary"
            onClick={() => {
              const closureId = closureToRemove;
              setClosureToRemove(null);
              if (closureId == null || !expected) return;
              void runSave(async () => {
                await mutations.removeClosure.mutateAsync({
                  closureId,
                  body: { expected_updated_at: expected },
                });
              });
            }}
          >
            {t("yms.settings.removeClosureConfirmAction")}
          </Button>
        </div>
      </Modal>
    </div>
  );
}

function DockRowEditor({
  dock,
  canWrite,
  labels,
  saving = false,
  onSave,
}: {
  dock: {
    id: number;
    code: string;
    name: string;
    kind: string;
    direction: string;
    is_active: boolean;
    out_of_service_note: string | null;
    sort_order: number;
  };
  canWrite: boolean;
  labels: { dock: string; ramp: string; save: string; saving: string };
  saving?: boolean;
  onSave: (body: Record<string, unknown>) => void;
}) {
  const { t } = useTranslation();
  const [name, setName] = useState(dock.name);
  const [kind, setKind] = useState(dock.kind);
  const [direction, setDirection] = useState(dock.direction);
  const [active, setActive] = useState(dock.is_active);
  const [note, setNote] = useState(dock.out_of_service_note ?? "");
  const [order, setOrder] = useState(dock.sort_order);

  useEffect(() => {
    setName(dock.name);
    setKind(dock.kind);
    setDirection(dock.direction);
    setActive(dock.is_active);
    setNote(dock.out_of_service_note ?? "");
    setOrder(dock.sort_order);
  }, [dock]);

  return (
    <tr className="border-b border-cabina-b1">
      <td className="px-3 py-2 font-mono">{dock.code}</td>
      <td className="px-3 py-2">
        <input
          value={name}
          disabled={!canWrite}
          onChange={(event) => setName(event.target.value)}
          className={`h-8 w-full rounded border border-cabina-b2 bg-cabina-s1 px-2 ${cabinaFocus}`}
        />
      </td>
      <td className="px-3 py-2">
        <select
          value={kind}
          disabled={!canWrite}
          onChange={(event) => setKind(event.target.value)}
          className={`h-8 rounded border border-cabina-b2 bg-cabina-s1 px-2 ${cabinaFocus}`}
        >
          <option value="dock">{labels.dock}</option>
          <option value="ramp">{labels.ramp}</option>
        </select>
      </td>
      <td className="px-3 py-2">
        <select
          value={direction}
          disabled={!canWrite}
          onChange={(event) => setDirection(event.target.value)}
          className={`h-8 rounded border border-cabina-b2 bg-cabina-s1 px-2 ${cabinaFocus}`}
        >
          <option value="inbound">{t("yms.direction.inbound")}</option>
          <option value="outbound">{t("yms.direction.outbound")}</option>
          <option value="both">{t("yms.direction.both")}</option>
        </select>
      </td>
      <td className="px-3 py-2">
        <input type="checkbox" checked={active} disabled={!canWrite} onChange={(event) => setActive(event.target.checked)} />
      </td>
      <td className="px-3 py-2">
        <input
          value={note}
          disabled={!canWrite || active}
          onChange={(event) => setNote(event.target.value)}
          className={`h-8 w-full rounded border border-cabina-b2 bg-cabina-s1 px-2 ${cabinaFocus}`}
        />
      </td>
      <td className="px-3 py-2">
        <input
          type="number"
          value={order}
          disabled={!canWrite}
          onChange={(event) => setOrder(Number(event.target.value))}
          className={`h-8 w-20 rounded border border-cabina-b2 bg-cabina-s1 px-2 ${cabinaFocus}`}
        />
      </td>
      <td className="px-3 py-2">
        {canWrite ? (
          <Button
            variant="secondary"
            busy={saving}
            onClick={() =>
              onSave({
                name,
                kind,
                direction,
                sort_order: order,
                is_active: active,
                out_of_service_note: note || null,
              })
            }
          >
            {saving ? labels.saving : labels.save}
          </Button>
        ) : null}
      </td>
    </tr>
  );
}

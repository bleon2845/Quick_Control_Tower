"use client";

import { useRef } from "react";
import { TimeChips, type TimeChipsStatus } from "@/features/yms/components/request/TimeChips";
import { formatDurationText, nextSevenSiteDays } from "@/features/yms/model/request-form";
import { handleRadiogroupKeyDown, radiogroupTabIndex } from "@/features/yms/model/radiogroup-keyboard";
import { formatSiteTime, todayInSiteZone } from "@/features/yms/model/format";
import type {
  AppointmentDirection,
  AvailableSlot,
  YmsClient,
  YmsSite,
} from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useDelayedLoading } from "@/shared/hooks/use-delayed-loading";
import { Field, TextField } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { SegmentedControl } from "@/shared/ui/segmented-control";

type ScheduleStepProps = {
  sites: YmsSite[];
  clients: YmsClient[];
  isClient: boolean;
  clientLabel: string;
  direction: AppointmentDirection;
  siteId: number | null;
  clientId: number | null;
  day: string | null;
  startAt: string | null;
  endAt: string | null;
  timeZone: string;
  locale: string;
  slots: AvailableSlot[];
  ends: string[];
  slotsPending: boolean;
  slotsError: boolean;
  endsPending: boolean;
  endsError: boolean;
  errors: Record<string, string>;
  onDirection: (direction: AppointmentDirection) => void;
  onSiteId: (id: number) => void;
  onClientId: (id: number | null) => void;
  onDay: (day: string) => void;
  onStartAt: (startAt: string) => void;
  onEndAt: (endAt: string) => void;
  onRetrySlots: () => void;
  onRetryEnds: () => void;
};

function dayChipLabel(day: string, locale: string): { weekday: string; dayNum: string } {
  const date = new Date(`${day}T00:00:00Z`);
  return {
    weekday: new Intl.DateTimeFormat(locale, { weekday: "short", timeZone: "UTC" }).format(date),
    dayNum: new Intl.DateTimeFormat(locale, { day: "numeric", timeZone: "UTC" }).format(date),
  };
}

function queryStatus(pending: boolean, error: boolean): TimeChipsStatus {
  if (pending) return "pending";
  if (error) return "error";
  return "success";
}

export function ScheduleStep({
  sites,
  clients,
  isClient,
  clientLabel,
  direction,
  siteId,
  clientId,
  day,
  startAt,
  endAt,
  timeZone,
  locale,
  slots,
  ends,
  slotsPending,
  slotsError,
  endsPending,
  endsError,
  errors,
  onDirection,
  onSiteId,
  onClientId,
  onDay,
  onStartAt,
  onEndAt,
  onRetrySlots,
  onRetryEnds,
}: ScheduleStepProps) {
  const { t } = useTranslation();
  const dateRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const dateInputRef = useRef<HTMLInputElement>(null);
  const showSlotsLoader = useDelayedLoading(slotsPending);
  const showEndsLoader = useDelayedLoading(endsPending);
  const selectClass = `h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`;
  const today = todayInSiteZone(timeZone);
  const weekDays = nextSevenSiteDays(today);
  const extraDay = day && !weekDays.includes(day) ? day : null;
  const dateOptions = extraDay ? [...weekDays, extraDay] : weekDays;
  const selectedDayIndex = day ? dateOptions.indexOf(day) : -1;

  const startOptions = slots.map((slot) => ({
    value: slot.start_at,
    label: formatSiteTime(slot.start_at, timeZone, locale),
  }));
  const endOptions = ends.map((end) => ({
    value: end,
    label: formatSiteTime(end, timeZone, locale),
  }));

  const duration =
    startAt && endAt
      ? formatDurationText(
          Math.round((new Date(endAt).getTime() - new Date(startAt).getTime()) / 60_000),
        )
      : null;

  function openDatePicker() {
    const input = dateInputRef.current;
    if (!input) return;
    try {
      if (typeof input.showPicker === "function") {
        input.showPicker();
        return;
      }
    } catch {
      // Fallback below when showPicker is missing or blocked.
    }
    input.focus();
    input.click();
  }

  return (
    <div className="space-y-5">
      <Field id="yms-direction" label={t("yms.form.operationType")} required>
        <select
          id="yms-direction"
          value={direction}
          onChange={(event) => onDirection(event.target.value as AppointmentDirection)}
          className={selectClass}
        >
          <option value="inbound">{t("yms.form.operationInbound")}</option>
          <option value="outbound" disabled>
            {t("yms.form.operationOutbound")}
          </option>
        </select>
      </Field>

      <Field id="yms-site" label={t("yms.form.site")} required error={errors.site}>
        {sites.length <= 2 ? (
          <SegmentedControl
            label={t("yms.form.site")}
            value={String(siteId ?? "")}
            options={sites.map((site) => ({ id: String(site.id), label: site.name }))}
            onChange={(id) => onSiteId(Number(id))}
          />
        ) : (
          <select
            id="yms-site"
            value={siteId ?? ""}
            onChange={(event) => onSiteId(Number(event.target.value))}
            className={selectClass}
          >
            {sites.map((site) => (
              <option key={site.id} value={site.id}>
                {site.name}
              </option>
            ))}
          </select>
        )}
      </Field>

      {isClient ? (
        <Field id="yms-client" label={t("yms.form.client")}>
          <TextField id="yms-client" value={clientLabel} readOnly aria-label={t("yms.form.clientReadonly")} />
        </Field>
      ) : (
        <Field id="yms-client" label={t("yms.form.client")} required error={errors.client}>
          <select
            id="yms-client"
            value={clientId ?? ""}
            onChange={(event) => onClientId(event.target.value ? Number(event.target.value) : null)}
            className={selectClass}
          >
            <option value="">—</option>
            {clients.map((client) => (
              <option key={client.id} value={client.id}>
                {client.name}
              </option>
            ))}
          </select>
        </Field>
      )}

      <div>
        <p id="yms-day-label" className="mb-2 text-[13px] font-semibold text-cabina-t2">
          {t("yms.form.date")}
          <span className="text-cabina-neg"> *</span>
        </p>
        <div
          role="radiogroup"
          aria-labelledby="yms-day-label"
          aria-describedby={errors.day ? "yms-day-error" : undefined}
          className="flex flex-wrap gap-2"
        >
          {dateOptions.map((option, index) => {
            const checked = day === option;
            const chip = dayChipLabel(option, locale);
            return (
              <button
                key={option}
                ref={(node) => {
                  dateRefs.current[index] = node;
                }}
                type="button"
                role="radio"
                aria-checked={checked}
                tabIndex={radiogroupTabIndex(index, selectedDayIndex, selectedDayIndex >= 0)}
                onClick={() => onDay(option)}
                onKeyDown={(event) =>
                  handleRadiogroupKeyDown(
                    event,
                    index,
                    dateOptions.length,
                    (next) => dateRefs.current[next]?.focus(),
                    (next) => onDay(dateOptions[next]),
                  )
                }
                className={`flex h-14 w-14 flex-col items-center justify-center rounded-lg border ${cabinaFocus} ${
                  checked
                    ? "border-cabina-y bg-cabina-y text-cabina-on-y"
                    : "border-cabina-b2 bg-cabina-s1 text-cabina-t1 hover:bg-cabina-s2"
                }`}
              >
                <span className="text-[10px] font-semibold uppercase tracking-wide">{chip.weekday}</span>
                <span className="font-mono text-[16px] font-semibold leading-none">{chip.dayNum}</span>
              </button>
            );
          })}
          <button
            type="button"
            className={`flex h-14 items-center justify-center rounded-lg border border-dashed border-cabina-b2 bg-cabina-s1 px-3 text-[12px] font-semibold text-cabina-t2 hover:bg-cabina-s2 ${cabinaFocus}`}
            onClick={openDatePicker}
          >
            {t("yms.form.pickAnotherDate")}
          </button>
          <input
            ref={dateInputRef}
            type="date"
            className="sr-only"
            tabIndex={-1}
            value={day && weekDays.includes(day) ? "" : (day ?? "")}
            min={today}
            onChange={(event) => {
              if (event.target.value) onDay(event.target.value);
            }}
            aria-hidden="true"
          />
        </div>
        {errors.day ? (
          <p id="yms-day-error" className="mt-1 text-[13px] text-cabina-neg" role="alert">
            {errors.day}
          </p>
        ) : null}
      </div>

      <TimeChips
        id="yms-start"
        label={t("yms.form.startTime")}
        options={startOptions}
        value={startAt}
        status={queryStatus(slotsPending, slotsError)}
        showLoader={showSlotsLoader}
        loadingLabel={t("yms.form.loadingSlots")}
        emptyLabel={t("yms.form.noSlots")}
        loadErrorLabel={t("yms.form.timesLoadError")}
        retryLabel={t("yms.form.tryAgain")}
        error={errors.start}
        onChange={onStartAt}
        onRetry={onRetrySlots}
      />

      {startAt ? (
        <TimeChips
          id="yms-end"
          label={t("yms.form.endTime")}
          options={endOptions}
          value={endAt}
          status={queryStatus(endsPending, endsError)}
          showLoader={showEndsLoader}
          loadingLabel={t("yms.form.loadingSlots")}
          emptyLabel={t("yms.form.noEnds")}
          loadErrorLabel={t("yms.form.timesLoadError")}
          retryLabel={t("yms.form.tryAgain")}
          error={errors.end}
          onChange={onEndAt}
          onRetry={onRetryEnds}
        />
      ) : null}

      {duration ? (
        <p className="text-[13px] text-cabina-t2">
          {t("yms.form.duration")}: <span className="font-semibold text-cabina-t1">{duration}</span>
        </p>
      ) : null}
    </div>
  );
}

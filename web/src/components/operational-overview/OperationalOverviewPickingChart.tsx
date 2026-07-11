"use client";

import { memo, useEffect, useMemo, useState } from "react";
import {
  buildBubbleOption,
  buildStackedBlockBarOption,
} from "@/components/operational-overview/operationalOverviewChartOptions";
import { seriesColor } from "@/components/operational-overview/operationalArrivalChartColors";
import EChart from "@/components/kpi/charts/EChart";
import type { OperationalOverviewPickingProfile } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewPickingChartProps = {
  pickingHourly: OperationalOverviewPickingProfile;
};

function OperationalOverviewPickingChartInner({
  pickingHourly,
}: OperationalOverviewPickingChartProps) {
  const { t } = useTranslation();

  const defaultDate = useMemo(() => {
    if (pickingHourly.availableDates.includes(pickingHourly.date)) {
      return pickingHourly.date;
    }
    return pickingHourly.availableDates.at(-1) ?? "";
  }, [pickingHourly.availableDates, pickingHourly.date]);

  const [selectedDate, setSelectedDate] = useState(defaultDate);

  useEffect(() => {
    if (!pickingHourly.availableDates.includes(selectedDate)) {
      setSelectedDate(defaultDate);
    }
  }, [defaultDate, pickingHourly.availableDates, selectedDate]);

  const resolveSeriesLabel = (key: string) => {
    if (key === "PICKING_START") return t("operationalOverview.pickingStartSeries");
    if (key === "PICKING_FINISH") return t("operationalOverview.pickingFinishSeries");
    return key;
  };

  const hourlyDataset = useMemo(
    () => (selectedDate ? pickingHourly.byHourByDate[selectedDate] : undefined),
    [pickingHourly.byHourByDate, selectedDate],
  );

  const axisName = t("operationalOverview.pickingHourlyAxis");

  const byDateOption = useMemo(
    () =>
      buildStackedBlockBarOption(
        pickingHourly.byDate,
        resolveSeriesLabel,
        seriesColor,
        t("operationalOverview.pickingHourlyEmpty"),
        axisName,
        pickingHourly.byDate.categories.length > 8 ? 35 : 0,
      ),
    [pickingHourly.byDate, t, axisName],
  );

  const byHourOption = useMemo(
    () =>
      buildBubbleOption(
        hourlyDataset ?? { categories: [], series: [] },
        resolveSeriesLabel,
        seriesColor,
        t("operationalOverview.pickingByHourEmpty"),
        axisName,
      ),
    [hourlyDataset, t, axisName],
  );

  return (
    <div className="mb-5 overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br from-[#1c2030] via-[#151821] to-[#101218] p-4 shadow-xl shadow-black/30 sm:p-5">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <h3 className="font-display text-base font-bold uppercase tracking-wide text-white">
          {t("operationalOverview.pickingHourlyTitle")}
        </h3>

        <label className="flex flex-col gap-1 text-xs text-quick-gray-light">
          {t("operationalOverview.pickingDateFilter")}
          <select
            value={selectedDate}
            onChange={(event) => setSelectedDate(event.target.value)}
            disabled={pickingHourly.availableDates.length === 0}
            className="rounded-lg border border-white/15 bg-[#12151c] px-3 py-2 text-sm text-white outline-none focus:border-quick-yellow/50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {pickingHourly.availableDates.length === 0 ? (
              <option value="">{t("operationalOverview.pickingByHourEmpty")}</option>
            ) : (
              pickingHourly.availableDates.map((date) => (
                <option key={date} value={date}>
                  {date}
                </option>
              ))
            )}
          </select>
        </label>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-quick-gray-light">
            {t("operationalOverview.pickingByDateTitle")}
          </p>
          <EChart option={byDateOption} height={320} />
        </div>

        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-quick-gray-light">
            {t("operationalOverview.pickingByHourTitle")}
            {selectedDate ? ` · ${selectedDate}` : ""}
          </p>
          <EChart option={byHourOption} height={320} />
        </div>
      </div>
    </div>
  );
}

export default memo(OperationalOverviewPickingChartInner);

"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import { ChevronDown } from "lucide-react";
import EChart from "@/components/kpi/charts/EChart";
import type { OperationalHourlyRow, OperationalHourlyView } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";
import { fmt, panelClass } from "./hourlyFormat";

function cssToken(name: string) {
  if (typeof document === "undefined") return "transparent";
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "transparent";
}

function hexAlpha(hex: string, alpha: number) {
  const raw = hex.replace("#", "");
  if (raw.length !== 6) return hex;
  const value = Number.parseInt(raw, 16);
  return `rgba(${(value >> 16) & 255},${(value >> 8) & 255},${value & 255},${alpha})`;
}

type Props = { data: OperationalHourlyView };

type CompareId = "arrived" | "pickingFinished" | "packed" | "despatched" | "open" | "lastWeek";

const BAR_SERIES: CompareId[] = ["arrived", "pickingFinished", "packed", "despatched"];

const OPTIONS: { id: CompareId; labelKey: string }[] = [
  { id: "arrived", labelKey: "created" },
  { id: "pickingFinished", labelKey: "picked" },
  { id: "packed", labelKey: "packed" },
  { id: "despatched", labelKey: "despatched" },
  { id: "open", labelKey: "openSeries" },
  { id: "lastWeek", labelKey: "lastWeek" },
];

const DEFAULT_SELECTION: CompareId[] = ["arrived", "despatched", "open", "lastWeek"];

const SERIES_COLOR: Record<CompareId, string> = {
  arrived: "var(--t1)",
  pickingFinished: "var(--warn)",
  packed: "var(--chart-compare)",
  despatched: "var(--y)",
  open: "var(--y-ink)",
  lastWeek: "var(--t2)",
};

function seriesValue(row: OperationalHourlyRow, id: CompareId): number | null {
  if (id === "open") return row.openOrders;
  if (id === "lastWeek") return row.arrivedLastWeek;
  if (id === "arrived") return row.arrived;
  if (id === "pickingFinished") return row.pickingFinished;
  if (id === "packed") return row.packed;
  return row.despatched;
}

function peakField(
  rows: OperationalHourlyRow[],
  read: (row: OperationalHourlyRow) => number | null,
): { label: string; value: number } | null {
  let best: { label: string; value: number } | null = null;
  for (const row of rows) {
    if (row.isFuture) continue;
    const value = read(row) ?? 0;
    if (value > 0 && (best == null || value > best.value)) best = { label: row.label.slice(0, 2), value };
  }
  return best;
}

const SHADE_BANDS = [
  { key: "arrived" as const, color: "color-mix(in srgb, var(--t1) 10%, transparent)", labelKey: "shadeArrived" },
  { key: "picked" as const, color: "color-mix(in srgb, var(--warn) 28%, transparent)", labelKey: "shadePicked" },
  { key: "despatched" as const, color: "color-mix(in srgb, var(--y) 38%, transparent)", labelKey: "shadeDespatched" },
];

function peakOf(rows: OperationalHourlyRow[], id: CompareId): { label: string; value: number } | null {
  let best: { label: string; value: number } | null = null;
  for (const row of rows) {
    if (row.isFuture || id === "lastWeek") continue;
    const value = seriesValue(row, id) ?? 0;
    if (value > 0 && (best == null || value > best.value)) best = { label: row.label.slice(0, 2), value };
  }
  return best;
}

export default function OperationalHourlyChart({ data }: Props) {
  const { t, locale } = useTranslation();
  const menuId = useId();
  const menuRef = useRef<HTMLDivElement>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [selected, setSelected] = useState<CompareId[]>(DEFAULT_SELECTION);
  const asOfTime = data.asOf.slice(11, 16);
  const currentLabel = String(data.currentHour).padStart(2, "0");
  const selectedSet = useMemo(() => new Set(selected), [selected]);

  useEffect(() => {
    if (!menuOpen) return;
    const onPointer = (event: MouseEvent) => {
      if (!menuRef.current?.contains(event.target as Node)) setMenuOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  const toggle = (id: CompareId) => {
    setSelected((current) => {
      if (current.includes(id)) {
        if (current.length === 1) return current;
        return current.filter((item) => item !== id);
      }
      return OPTIONS.map((option) => option.id).filter((item) => item === id || current.includes(item));
    });
  };

  const option = useMemo<EChartsOption>(() => {
    const ink = cssToken("--t1");
    const ink2 = cssToken("--t2");
    const yellow = cssToken("--y");
    const gold = cssToken("--y-ink");
    const warn = cssToken("--warn");
    const compare = cssToken("--chart-compare");
    const rule = cssToken("--b1");
    const SERIES_COLOR: Record<CompareId, string> = {
      arrived: ink,
      pickingFinished: warn,
      packed: compare,
      despatched: yellow,
      open: gold,
      lastWeek: ink2,
    };
    const HOURLY_COLORS = { ink, ink2, ink3: ink2, yellow, gold, rule };
    const shadePaint = [hexAlpha(ink, 0.1), hexAlpha(warn, 0.28), hexAlpha(yellow, 0.38)];
    const labels = data.hours.map((row) => row.label.slice(0, 2));
    const bars = BAR_SERIES.filter((id) => selectedSet.has(id));
    const showOpen = selectedSet.has("open");
    const showLastWeek = selectedSet.has("lastWeek") && data.hours.some((row) => row.arrivedLastWeek != null);
    const openNow = data.hours.find((row) => row.isCurrent)?.openOrders;
    const shades = [
      { ...SHADE_BANDS[0], color: shadePaint[0], peak: peakField(data.hours, (row) => row.arrived) },
      { ...SHADE_BANDS[1], color: shadePaint[1], peak: peakField(data.hours, (row) => row.inPicked) },
      { ...SHADE_BANDS[2], color: shadePaint[2], peak: peakField(data.hours, (row) => row.despatched) },
    ].filter((band): band is (typeof band & { peak: { label: string; value: number } }) => band.peak != null);

    const maxUp = Math.max(
      10,
      ...data.hours.flatMap((row) =>
        bars.map((id) => (row.isFuture ? 0 : seriesValue(row, id) ?? 0)).concat(showLastWeek ? [row.arrivedLastWeek ?? 0] : []),
      ),
    );
    const rawSpan = maxUp * 1.18;
    const step = rawSpan > 100 ? 50 : rawSpan > 40 ? 20 : 10;
    const span = Math.ceil(rawSpan / step) * step;

    const marks = {
      markArea:
        shades.length > 0
          ? {
              silent: true,
              data: shades.map((band) => [
                {
                  xAxis: band.peak.label,
                  itemStyle: { color: band.color },
                },
                { xAxis: band.peak.label },
              ]),
            }
          : undefined,
      markLine: {
        silent: true,
        symbol: "none" as const,
        lineStyle: { color: HOURLY_COLORS.yellow, width: 3, type: "solid" as const },
        label: {
          formatter: asOfTime,
          position: "end" as const,
          color: HOURLY_COLORS.yellow,
          backgroundColor: HOURLY_COLORS.ink,
          padding: [3, 6] as [number, number],
          borderRadius: 4,
          fontWeight: 700,
        },
        data: [{ xAxis: currentLabel, name: asOfTime }],
      },
    };

    const series: object[] = bars.map((id, index) => ({
      name: t(`operationalOverview.hourly.${OPTIONS.find((option) => option.id === id)?.labelKey}`),
      type: "bar",
      barGap: "20%",
      barWidth: bars.length === 1 ? "46%" : undefined,
      data: data.hours.map((row) => {
        if (row.isFuture) return null;
        const value = seriesValue(row, id);
        return {
          value,
          itemStyle: {
            color: row.isCurrent && id === "arrived" ? HOURLY_COLORS.ink2 : SERIES_COLOR[id],
            borderRadius: [2, 2, 0, 0],
          },
        };
      }),
      label:
        bars.length === 1
          ? {
              show: true,
              position: "top",
              color: HOURLY_COLORS.ink,
              fontWeight: 600,
              fontSize: 10.5,
              formatter: (point: { value?: number | null }) => (point.value ? String(point.value) : ""),
            }
          : { show: false },
      ...(index === 0 ? marks : {}),
    }));

    if (showOpen) {
      const openIndex = data.hours.findIndex((row) => row.isCurrent);
      const openRow = openIndex >= 0 ? data.hours[openIndex] : null;
      series.push({
        name: t("operationalOverview.hourly.openSeries"),
        type: "line",
        yAxisIndex: 1,
        data: data.hours.map((row) => (row.isFuture ? null : row.openOrders)),
        symbol: "circle",
        symbolSize: 5,
        lineStyle: { color: HOURLY_COLORS.gold, width: 2.4 },
        itemStyle: { color: HOURLY_COLORS.gold },
        z: 5,
        markPoint:
          openRow && openNow != null
            ? {
                symbol: "circle",
                symbolSize: 8,
                itemStyle: { color: HOURLY_COLORS.gold },
                label: {
                  formatter: `${t("operationalOverview.hourly.openSeries")} ${openNow}`,
                  position: "right",
                  color: HOURLY_COLORS.gold,
                  fontWeight: 700,
                  fontSize: 11,
                },
                data: [
                  {
                    name: t("operationalOverview.hourly.openSeries"),
                    coord: [labels[openIndex], openNow] as [string, number],
                    value: openNow,
                  },
                ],
              }
            : undefined,
        ...(series.length === 0 ? marks : {}),
      });
    }

    if (showLastWeek) {
      series.push({
        name: t("operationalOverview.hourly.lastWeek"),
        type: "line",
        data: data.hours.map((row) => row.arrivedLastWeek),
        symbol: "none",
        smooth: 0.25,
        lineStyle: { color: HOURLY_COLORS.ink3, width: 1.6, type: [4, 4] },
        itemStyle: { color: HOURLY_COLORS.ink3 },
        z: 4,
        ...(series.length === 0 ? marks : {}),
      });
    }

    return {
      animation: false,
      grid: { left: 44, right: showOpen ? 56 : 16, top: 36, bottom: 28 },
      legend: { show: false },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (value) => (value == null ? "—" : String(value)),
      },
      xAxis: {
        type: "category",
        data: labels,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: HOURLY_COLORS.ink } },
        axisLabel: {
          color: HOURLY_COLORS.ink3,
          formatter: (value: string) => (value === currentLabel ? `{b|${value}}` : value),
          rich: { b: { color: HOURLY_COLORS.ink, fontWeight: 700 } },
        },
      },
      yAxis: [
        {
          type: "value",
          min: 0,
          max: span,
          axisLabel: {
            color: HOURLY_COLORS.ink3,
            formatter: (value: number) => String(Math.round(value)),
          },
          splitLine: { lineStyle: { color: HOURLY_COLORS.rule } },
        },
        {
          type: "value",
          min: 0,
          show: showOpen,
          splitNumber: 4,
          axisLabel: { color: HOURLY_COLORS.gold },
          splitLine: { show: false },
        },
      ],
      series: series as EChartsOption["series"],
    };
  }, [asOfTime, currentLabel, data.hours, locale, selectedSet, t]);

  const lastWeekDate = useMemo(() => {
    const [year, month, day] = data.date.split("-").map(Number);
    const date = new Date(Date.UTC(year, (month ?? 1) - 1, day ?? 1));
    date.setUTCDate(date.getUTCDate() - 7);
    return new Intl.DateTimeFormat(locale === "es" ? "es" : "en", {
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    }).format(date);
  }, [data.date, locale]);

  const legend = OPTIONS.filter((item) => selectedSet.has(item.id));
  const shadeLegend = [
    { ...SHADE_BANDS[0], peak: peakField(data.hours, (row) => row.arrived) },
    { ...SHADE_BANDS[1], peak: peakField(data.hours, (row) => row.inPicked) },
    { ...SHADE_BANDS[2], peak: peakField(data.hours, (row) => row.despatched) },
  ].filter((band): band is (typeof band & { peak: { label: string; value: number } }) => band.peak != null);
  const legendLabel = (id: CompareId, labelKey: string) => {
    if (id === "lastWeek") return fmt(t("operationalOverview.hourly.lastWeekOn"), { date: lastWeekDate });
    if (id === "open") return t(`operationalOverview.hourly.${labelKey}`);
    const peak = peakOf(data.hours, id);
    const label = t(`operationalOverview.hourly.${labelKey}`);
    return peak ? fmt(t("operationalOverview.hourly.peakAt"), { label, hour: `${peak.label}:00`, n: peak.value }) : label;
  };

  return (
    <div className={panelClass}>
      <div className="flex flex-wrap items-start justify-between gap-3 px-4 pt-3">
        <div className="min-w-[240px] flex-1">
          {data.mostProductive ? (
            <p className="text-[13px] leading-snug text-cabina-t1">
              {fmt(t("operationalOverview.hourly.mostProductiveBody"), {
                n: data.mostProductive.pickingFinished,
                p: data.mostProductive.pickers,
                per: data.mostProductive.perPicker ?? "—",
              })}{" "}
              {data.mostProductive.peakDespatchHour
                ? fmt(t("operationalOverview.hourly.peakDespatch"), {
                    hour: data.mostProductive.peakDespatchHour,
                    n: data.mostProductive.peakDespatch,
                  })
                : null}
            </p>
          ) : (
            <p className="text-[13px] text-cabina-t2">{t("operationalOverview.hourly.noProductive")}</p>
          )}
          <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11.5px] text-cabina-t2">
            {shadeLegend.map((band) => (
              <span key={band.key} className="inline-flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-[2px]" style={{ background: band.color }} />
                {t(`operationalOverview.hourly.${band.labelKey}`)} {band.peak.label}:00
              </span>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
          <div className="flex flex-wrap gap-x-3 text-xs text-cabina-t2">
            {legend.map((item) => (
              <span key={item.id} className="inline-flex items-center gap-1.5">
                <span
                  className="inline-block rounded-[2px]"
                  style={
                    item.id === "open" || item.id === "lastWeek"
                      ? {
                          width: 14,
                          height: 0,
                          borderTop: item.id === "lastWeek" ? `2px dashed ${SERIES_COLOR[item.id]}` : `2px solid ${SERIES_COLOR[item.id]}`,
                        }
                      : { width: 8, height: 8, background: SERIES_COLOR[item.id] }
                  }
                />
                {legendLabel(item.id, item.labelKey)}
              </span>
            ))}
          </div>
          <div className="relative" ref={menuRef}>
            <button
              type="button"
              aria-expanded={menuOpen}
              aria-controls={menuId}
              onClick={() => setMenuOpen((open) => !open)}
              className="inline-flex items-center gap-1.5 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-2.5 py-1 text-[12px] font-medium text-cabina-t1 hover:border-cabina-t1"
            >
              {t("operationalOverview.hourly.compareStatuses")}
              <ChevronDown className={`h-3.5 w-3.5 transition ${menuOpen ? "rotate-180" : ""}`} strokeWidth={1.75} />
            </button>
            {menuOpen ? (
              <ul
                id={menuId}
                role="listbox"
                aria-label={t("operationalOverview.hourly.compareStatuses")}
                aria-multiselectable
                className="absolute right-0 z-20 mt-1 w-72 rounded-[8px] border border-cabina-b1 bg-cabina-s1 p-1.5 shadow-[0_8px_24px_rgba(28,27,25,0.12)]"
              >
                {OPTIONS.map((item) => {
                  const checked = selectedSet.has(item.id);
                  return (
                    <li key={item.id}>
                      <label className="flex cursor-pointer items-center gap-2 rounded-[6px] px-2 py-1.5 text-[13px] text-cabina-t1 hover:bg-cabina-s3">
                        <input
                          type="checkbox"
                          role="option"
                          aria-selected={checked}
                          checked={checked}
                          onChange={() => toggle(item.id)}
                          className="h-3.5 w-3.5 accent-ledger-ink"
                        />
                        <span className="h-2 w-2 shrink-0 rounded-[2px]" style={{ background: SERIES_COLOR[item.id] }} />
                        {item.id === "lastWeek"
                          ? fmt(t("operationalOverview.hourly.lastWeekOn"), { date: lastWeekDate })
                          : t(`operationalOverview.hourly.${item.labelKey}`)}
                      </label>
                    </li>
                  );
                })}
              </ul>
            ) : null}
          </div>
        </div>
      </div>
      <div className="px-2 pb-2">
        <EChart option={option} height={340} />
      </div>
    </div>
  );
}

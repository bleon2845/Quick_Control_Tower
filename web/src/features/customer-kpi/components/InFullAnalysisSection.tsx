"use client";

import { useEffect, useMemo, useState } from "react";
import { apiGetOutboundInFullAnalysis } from "@/features/customer-kpi/api";
import { formatNumber, formatPct, MONTHS } from "@/lib/kpiFormat";
import KpiCard from "@/features/customer-kpi/components/KpiCard";
import { ChartCard } from "@/features/customer-kpi/charts/ChartCard";
import LazyEChart from "@/features/customer-kpi/charts/LazyEChart";
import { channelPieOption, monthlyInFullOption } from "@/features/customer-kpi/charts/options";
import InFullDetailTablePanel from "@/features/customer-kpi/components/InFullDetailTablePanel";
import KpiSectionTitle from "@/features/customer-kpi/components/KpiSectionTitle";
import { useTranslation } from "@/i18n/LanguageProvider";
import type {
  InFullFamilyCard,
  InFullSectionFilters,
  KpiFilterState,
  OutboundInFullAnalysis,
} from "@/types/kpi";

const BLANK_FILTER = "__blank__";
const DEFAULT_SECTION: InFullSectionFilters = { type: "All", responsible: "All", status: "All" };
const SECTION_MIN_HEIGHT = "min-h-[280px]";
const CARD_COLUMN_WIDTH = "lg:w-[220px] lg:min-w-[220px] lg:max-w-[220px]";
const CANONICAL_STATUSES = ["Approved", "Denied", "Pending"] as const;
type ChartView = "monthly" | "responsible" | "status";

type Props = {
  data?: OutboundInFullAnalysis;
  month: string;
  filters: KpiFilterState;
  onMonthChange: (month: string) => void;
};

function FilterSelect({
  label,
  value,
  options,
  onChange,
  blankLabel,
}: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
  blankLabel?: string;
}) {
  return (
    <div>
      <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">
        {label}
      </label>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="w-full rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-2 text-sm text-cabina-t1"
      >
        {options.map((option) => (
          <option key={option} value={option}>
            {option === BLANK_FILTER ? (blankLabel ?? option) : option}
          </option>
        ))}
      </select>
    </div>
  );
}

function canonicalStatus(value: unknown): string {
  const compact = String(value ?? "")
    .toUpperCase()
    .replace(/[^A-Z]/g, "");
  if (compact === "APPROVED" || compact === "APROVED") return "Approved";
  if (compact === "DENIED") return "Denied";
  if (compact === "PENDING") return "Pending";
  const text = String(value ?? "").trim();
  return text || "(Blank)";
}

function uniqueLabeledOptions(values: string[], extra: string[] = []): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const value of [...extra, ...values]) {
    const text = value.trim();
    if (!text || text === "All") continue;
    const key = text === BLANK_FILTER ? BLANK_FILTER : text.toUpperCase();
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(text);
  }
  return result;
}

function ChartViewButton({
  active,
  label,
  onClick,
}: {
  active: boolean;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-md px-3 py-1 text-xs font-semibold uppercase ${
        active ? "bg-cabina-y text-cabina-on-y" : "border border-cabina-b1 bg-cabina-s1 text-cabina-t2"
      }`}
    >
      {label}
    </button>
  );
}

function familyCardText(card: InFullFamilyCard | undefined): { value: string; sublabel: string } {
  if (!card) return { value: "—", sublabel: "—" };
  return {
    value: formatPct(card.pct),
    sublabel: `${formatNumber(card.orders)} / ${formatNumber(card.totalOrders)}`,
  };
}

export default function InFullAnalysisSection({
  data,
  month,
  filters,
  onMonthChange,
}: Props) {
  const { t } = useTranslation();
  const [section, setSection] = useState<InFullSectionFilters>(DEFAULT_SECTION);
  const [chartView, setChartView] = useState<ChartView>("monthly");

  const typeOptions = useMemo(() => {
    const historicRows = data?.yearRows ?? data?.rows ?? [];
    const fromHistory = historicRows.map((row) => String(row.type ?? "").trim());
    return ["All", ...uniqueLabeledOptions(fromHistory, data?.filterOptions.types ?? [])];
  }, [data?.filterOptions.types, data?.rows, data?.yearRows]);
  const responsibleOptions = useMemo(() => {
    const historicRows = data?.yearRows ?? data?.rows ?? [];
    const names = historicRows.map((row) => String(row.responsible ?? "").trim());
    const fromHistory = names.filter(Boolean);
    if (names.some((name) => !name)) fromHistory.push(BLANK_FILTER);
    return ["All", ...uniqueLabeledOptions(fromHistory, data?.filterOptions.responsibles ?? [])];
  }, [data?.filterOptions.responsibles, data?.rows, data?.yearRows]);
  const statusOptions = useMemo(() => {
    const historicRows = data?.yearRows ?? data?.rows ?? [];
    const fromHistory = historicRows.map((row) => canonicalStatus(row.status));
    return [
      "All",
      ...uniqueLabeledOptions(fromHistory, [...CANONICAL_STATUSES, ...(data?.filterOptions.statuses ?? [])]),
    ];
  }, [data?.filterOptions.statuses, data?.rows, data?.yearRows]);

  const filtersAreDefault =
    section.type === "All" && section.responsible === "All" && section.status === "All";
  const [sectionData, setSectionData] = useState<OutboundInFullAnalysis | null>(null);

  useEffect(() => {
    if (filtersAreDefault) {
      setSectionData(null);
      return;
    }
    const controller = new AbortController();
    setSectionData(null);
    apiGetOutboundInFullAnalysis(
      null,
      {
        year: filters.year,
        month: filters.month,
        period: filters.period,
        client: filters.client,
      },
      section,
      controller.signal,
    )
      .then((payload) => setSectionData(payload))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setSectionData(null);
      });
    return () => controller.abort();
  }, [
    filters.client,
    filters.month,
    filters.period,
    filters.year,
    filtersAreDefault,
    section,
  ]);

  const analysis = filtersAreDefault ? data : sectionData ?? undefined;
  const filteredRows = analysis?.rows ?? [];
  const shortageCard = familyCardText(analysis?.shortage);
  const overageCard = familyCardText(analysis?.overage);

  const shareRows = useMemo(() => {
    if (chartView === "monthly") return [];
    const rows = chartView === "responsible" ? analysis?.shareByResponsible : analysis?.shareByStatus;
    return rows ?? [];
  }, [analysis?.shareByResponsible, analysis?.shareByStatus, chartView]);
  const detailsChart = useMemo(
    () =>
      shareRows.length
        ? channelPieOption(shareRows.map((row) => ({ name: row.name, value: row.orders, percent: row.pct })))
        : null,
    [shareRows],
  );
  const showInFullPct =
    section.status === "All" || canonicalStatus(section.status) === "Approved";
  const monthlySeries = useMemo(() => analysis?.monthly ?? [], [analysis?.monthly]);
  const monthlyChart = useMemo(
    () =>
      monthlySeries.length
        ? monthlyInFullOption(monthlySeries, {
            showInFullPct,
            labels: {
              totalOrders: t("kpi.outbound.inFullTooltipTotal"),
              issues: t("kpi.outbound.inFullIssues"),
              approved: t("kpi.inFull.status.approved"),
              denied: t("kpi.inFull.status.denied"),
              pending: t("kpi.inFull.status.pending"),
              inFullPct: t("kpi.outbound.inFullPctLine"),
            },
          })
        : null,
    [monthlySeries, showInFullPct, t],
  );

  const showingMonthly = chartView === "monthly";
  const activeChart = showingMonthly ? monthlyChart : detailsChart;
  const chartTitle = showingMonthly
    ? showInFullPct
      ? t("kpi.outbound.inFullMonthly")
      : t("kpi.outbound.inFullMonthlyIssues")
    : chartView === "status"
      ? t("kpi.outbound.inFullShareStatus")
      : t("kpi.outbound.inFullShareResponsible");
  const emptyHint = t("kpi.outbound.noTableData");

  return (
    <section className="relative z-10">
      <KpiSectionTitle title={t("kpi.outbound.detailInFull")} />
      <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card mb-4 p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <FilterSelect
            label="Month"
            value={month}
            options={[...MONTHS]}
            onChange={onMonthChange}
          />
          <FilterSelect
            label={t("kpi.outbound.inFullFilterType")}
            value={section.type}
            options={typeOptions}
            onChange={(value) => setSection((current) => ({ ...current, type: value }))}
            blankLabel={t("kpi.outbound.inFullBlank")}
          />
          <FilterSelect
            label={t("kpi.outbound.inFullFilterResponsible")}
            value={section.responsible}
            options={responsibleOptions}
            onChange={(value) => setSection((current) => ({ ...current, responsible: value }))}
            blankLabel={t("kpi.outbound.inFullBlank")}
          />
          <FilterSelect
            label={t("kpi.outbound.inFullFilterStatus")}
            value={section.status}
            options={statusOptions}
            onChange={(value) => setSection((current) => ({ ...current, status: value }))}
            blankLabel={t("kpi.outbound.inFullBlank")}
          />
        </div>
      </div>

      <div
        className={`mb-4 grid grid-cols-1 gap-3 lg:grid-cols-[220px_minmax(0,1fr)] lg:items-stretch ${SECTION_MIN_HEIGHT}`}
      >
        <div className={`flex w-full flex-col gap-3 ${CARD_COLUMN_WIDTH} ${SECTION_MIN_HEIGHT}`}>
          <div className="flex min-h-0 flex-1 flex-col">
            <KpiCard
              label={t("kpi.outbound.inFullShortage")}
              value={shortageCard.value}
              sublabel={shortageCard.sublabel}
              accent="red"
              delta={analysis?.deltas.shortage_pct}
              deltaDrivesAccent={filtersAreDefault}
              reserveSublabelSpace
              reserveDeltaSpace
            />
          </div>
          <div className="flex min-h-0 flex-1 flex-col">
            <KpiCard
              label={t("kpi.outbound.inFullOverage")}
              value={overageCard.value}
              sublabel={overageCard.sublabel}
              accent="red"
              delta={analysis?.deltas.overage_pct}
              deltaDrivesAccent={filtersAreDefault}
              reserveSublabelSpace
              reserveDeltaSpace
            />
          </div>
        </div>
        <div className={`${SECTION_MIN_HEIGHT} h-full min-w-0`}>
          <ChartCard
            title={chartTitle}
            fillHeight
            className={`h-full ${SECTION_MIN_HEIGHT}`}
            exportFilename={
              showingMonthly ? "outbound-in-full-monthly" : `outbound-in-full-${chartView}`
            }
            empty={!activeChart}
            emptyMessage={emptyHint}
            headerExtra={
              <div className="flex flex-wrap justify-end gap-2">
                <ChartViewButton
                  active={chartView === "monthly"}
                  label={t("kpi.outbound.inFullChartMonthly")}
                  onClick={() => setChartView("monthly")}
                />
                <ChartViewButton
                  active={chartView === "responsible"}
                  label={t("kpi.outbound.inFullFilterResponsible")}
                  onClick={() => setChartView("responsible")}
                />
                <ChartViewButton
                  active={chartView === "status"}
                  label={t("kpi.outbound.inFullFilterStatus")}
                  onClick={() => setChartView("status")}
                />
              </div>
            }
          >
            {showingMonthly && monthlyChart ? (
              <LazyEChart
                option={monthlyChart}
                height="100%"
                className="h-full min-h-0"
                dataPointCount={monthlySeries.length}
                skeletonVariant="combo"
              />
            ) : null}
            {!showingMonthly && detailsChart ? (
              <LazyEChart option={detailsChart} height="100%" className="h-full min-h-0" skeletonVariant="pie" />
            ) : null}
          </ChartCard>
        </div>
      </div>

      <InFullDetailTablePanel rows={filteredRows} />
    </section>
  );
}

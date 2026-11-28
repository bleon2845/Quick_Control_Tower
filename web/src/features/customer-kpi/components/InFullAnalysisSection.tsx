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
  InFullMonthlyPoint,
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
  monthlyDespatched?: Array<{ label: string; totalOrders: number }>;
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

function matchesSection(row: Record<string, unknown>, section: InFullSectionFilters): boolean {
  if (section.type !== "All" && String(row.type ?? "").trim().toUpperCase() !== section.type.trim().toUpperCase()) {
    return false;
  }
  if (section.responsible !== "All") {
    const actual = String(row.responsible ?? "").trim();
    if (section.responsible === BLANK_FILTER) {
      if (actual) return false;
    } else if (actual.toUpperCase() !== section.responsible.trim().toUpperCase()) {
      return false;
    }
  }
  if (section.status !== "All" && canonicalStatus(row.status) !== canonicalStatus(section.status)) {
    return false;
  }
  return true;
}

function uniqueOrderCount(rows: Record<string, unknown>[]): number {
  return new Set(rows.map((row) => `${String(row.customer ?? "").toUpperCase()}::${String(row.orderNumber ?? "")}`)).size;
}

function orderKey(row: Record<string, unknown>): string {
  return `${String(row.customer ?? "").toUpperCase()}::${String(row.orderNumber ?? "")}`;
}

function monthLabelFromDate(value: unknown): string | null {
  const text = String(value ?? "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return null;
  const date = new Date(`${text}T00:00:00`);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString("en-US", { month: "short", year: "numeric" });
}

type MonthIssueBuckets = {
  all: Set<string>;
  approved: Set<string>;
  denied: Set<string>;
  pending: Set<string>;
};

function emptyBuckets(): MonthIssueBuckets {
  return { all: new Set(), approved: new Set(), denied: new Set(), pending: new Set() };
}

function issueBucketsByMonth(
  rows: Record<string, unknown>[],
  section: Pick<InFullSectionFilters, "type" | "responsible">,
): Map<string, MonthIssueBuckets> {
  const typeResp: InFullSectionFilters = { type: section.type, responsible: section.responsible, status: "All" };
  const map = new Map<string, MonthIssueBuckets>();
  for (const row of rows) {
    if (!matchesSection(row, typeResp)) continue;
    const label = monthLabelFromDate(row.despatchDate);
    const key = orderKey(row);
    if (!label || !String(row.orderNumber ?? "").trim()) continue;
    const bucket = map.get(label) ?? emptyBuckets();
    bucket.all.add(key);
    const status = canonicalStatus(row.status);
    if (status === "Approved") bucket.approved.add(key);
    else if (status === "Denied") bucket.denied.add(key);
    else if (status === "Pending") bucket.pending.add(key);
    map.set(label, bucket);
  }
  return map;
}

function issueOrdersForStatus(point: InFullMonthlyPoint, status: string): number {
  if (status === "All") return point.issueOrders;
  const key = canonicalStatus(status);
  if (key === "Approved") return point.approvedOrders ?? 0;
  if (key === "Denied") return point.deniedOrders ?? 0;
  if (key === "Pending") return point.pendingOrders ?? 0;
  return point.issueOrders;
}

function monthlyPointsForSection(
  monthly: InFullMonthlyPoint[],
  yearRows: Record<string, unknown>[],
  section: InFullSectionFilters,
  despatchedTotals: Map<string, number>,
): InFullMonthlyPoint[] {
  const typeRespAll = section.type === "All" && section.responsible === "All";
  const buckets = typeRespAll ? null : issueBucketsByMonth(yearRows, section);
  const status = section.status === "All" ? "All" : canonicalStatus(section.status);

  return monthly.map((point) => {
    const totalOrders = despatchedTotals.get(point.label) ?? point.totalOrders;
    let approvedOrders = point.approvedOrders ?? 0;
    let deniedOrders = point.deniedOrders ?? 0;
    let pendingOrders = point.pendingOrders ?? 0;
    let allIssues = point.issueOrders;

    if (buckets) {
      const bucket = buckets.get(point.label);
      approvedOrders = bucket?.approved.size ?? 0;
      deniedOrders = bucket?.denied.size ?? 0;
      pendingOrders = bucket?.pending.size ?? 0;
      allIssues = bucket?.all.size ?? 0;
    }

    const overlay = {
      ...point,
      issueOrders: allIssues,
      approvedOrders,
      deniedOrders,
      pendingOrders,
      totalOrders,
    };
    const knownStatus = status === "All" || status === "Approved" || status === "Denied" || status === "Pending";
    const issueOrders = knownStatus
      ? issueOrdersForStatus(overlay, status)
      : uniqueOrderCount(
          yearRows.filter(
            (row) => monthLabelFromDate(row.despatchDate) === point.label && matchesSection(row, section),
          ),
        );

    const inFullOrders = Math.max(totalOrders - approvedOrders, 0);
    const inFullPct = totalOrders ? Math.round((inFullOrders / totalOrders) * 1000) / 10 : 0;
    return {
      ...point,
      issueOrders,
      approvedOrders,
      deniedOrders,
      pendingOrders,
      totalOrders,
      inFullOrders,
      inFullPct,
    };
  });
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
  monthlyDespatched,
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
  const monthlySeries = useMemo(() => {
    const despatchedTotals = new Map(
      (monthlyDespatched ?? []).map((point) => [point.label, point.totalOrders]),
    );
    return monthlyPointsForSection(
      data?.monthly ?? [],
      data?.yearRows ?? data?.rows ?? [],
      section,
      despatchedTotals,
    );
  }, [data?.monthly, data?.yearRows, data?.rows, monthlyDespatched, section]);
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

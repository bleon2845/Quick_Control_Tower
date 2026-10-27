"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { SectionTitle } from "@/components/kpi/KpiCard";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { businessLineHeatmapOption } from "@/components/commercial/charts/options";
import { useTranslation } from "@/i18n/LanguageProvider";
import type {
  CommercialBusinessLineHeatmap,
  CommercialFilterState,
  CommercialTablePage,
} from "@/types/commercial";

type Props = {
  filters: CommercialFilterState;
  openTotalRows: number;
  closedTotalRows: number;
  fetchPage: (
    filters: CommercialFilterState,
    table: "business_line_open" | "business_line_closed",
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<CommercialTablePage>;
};

const PAGE_SIZE = 200;

function heatmapHeight(owners: number): number {
  return Math.max(280, 88 + Math.max(owners, 1) * 52);
}

function HeatmapBlock({
  title,
  subtitle,
  exportFilename,
  csvFilename,
  matrix,
  rows,
  columns,
}: {
  title: string;
  subtitle: string;
  exportFilename: string;
  csvFilename: string;
  matrix: CommercialBusinessLineHeatmap | null;
  rows: Record<string, unknown>[];
  columns: string[];
}) {
  const { t } = useTranslation();
  const option = useMemo(
    () => (matrix && matrix.owners.length ? businessLineHeatmapOption(matrix) : null),
    [matrix],
  );
  const height = heatmapHeight(matrix?.owners.length ?? 0);

  if (!option) return null;

  return (
    <ChartCard
      title={title}
      subtitle={subtitle}
      exportFilename={exportFilename}
      height={height}
      headerExtra={
        rows.length > 0 ? (
          <TableCsvExportButton
            rows={rows}
            columns={columns.length ? columns : Object.keys(rows[0] ?? {})}
            totalRows={rows.length}
            downloadFilename={csvFilename}
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-ledger-rule bg-ledger-surface px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink"
          />
        ) : null
      }
    >
      {option ? (
        <LazyEChart option={option} height={height} skeletonVariant="bar" />
      ) : (
        <p className="py-8 text-center text-sm text-quick-gray-light">{t("commercial.noTableData")}</p>
      )}
    </ChartCard>
  );
}

export default function BusinessLineCombinedPanel({
  filters,
  openTotalRows,
  closedTotalRows,
  fetchPage,
}: Props) {
  const { t } = useTranslation();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [openHeatmap, setOpenHeatmap] = useState<CommercialBusinessLineHeatmap | null>(null);
  const [closedHeatmap, setClosedHeatmap] = useState<CommercialBusinessLineHeatmap | null>(null);
  const [openRows, setOpenRows] = useState<Record<string, unknown>[]>([]);
  const [closedRows, setClosedRows] = useState<Record<string, unknown>[]>([]);
  const [openColumns, setOpenColumns] = useState<string[]>([]);
  const [closedColumns, setClosedColumns] = useState<string[]>([]);

  const totalRows = openTotalRows + closedTotalRows;

  const load = useCallback(
    async (signal: AbortSignal) => {
      if (totalRows <= 0) {
        setOpenHeatmap(null);
        setClosedHeatmap(null);
        setOpenRows([]);
        setClosedRows([]);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const [openRes, closedRes] = await Promise.all([
          openTotalRows > 0
            ? fetchPage(filters, "business_line_open", 1, Math.min(PAGE_SIZE, Math.max(openTotalRows, 1)), signal)
            : Promise.resolve({
                rows: [] as Record<string, string>[],
                columns: [] as string[],
                totalRows: 0,
                heatmapMatrix: undefined,
              }),
          closedTotalRows > 0
            ? fetchPage(
                filters,
                "business_line_closed",
                1,
                Math.min(PAGE_SIZE, Math.max(closedTotalRows, 1)),
                signal,
              )
            : Promise.resolve({
                rows: [] as Record<string, string>[],
                columns: [] as string[],
                totalRows: 0,
                heatmapMatrix: undefined,
              }),
        ]);
        setOpenHeatmap(openRes.heatmapMatrix ?? null);
        setClosedHeatmap(closedRes.heatmapMatrix ?? null);
        setOpenRows(openRes.rows as Record<string, unknown>[]);
        setClosedRows(closedRes.rows as Record<string, unknown>[]);
        setOpenColumns(openRes.columns ?? []);
        setClosedColumns(closedRes.columns ?? []);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : t("commercial.failedToLoadTable"));
        setOpenHeatmap(null);
        setClosedHeatmap(null);
        setOpenRows([]);
        setClosedRows([]);
      } finally {
        setLoading(false);
      }
    },
    [closedTotalRows, fetchPage, filters, openTotalRows, t, totalRows],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  if (totalRows <= 0) return null;

  const hasOpen = Boolean(openHeatmap?.owners.length);
  const hasClosed = Boolean(closedHeatmap?.owners.length);

  return (
    <div className="mb-6">
      <SectionTitle>{t("commercial.businessLineCombined")}</SectionTitle>
      <p className="mb-3 text-xs text-ledger-ink-2">
        {t("commercial.businessLineHeatmapHint")}
        {loading ? "…" : ""}
      </p>
      {error ? <p className="mb-3 text-sm text-red-300">{error}</p> : null}
      <div className="space-y-4">
        {hasOpen ? (
          <HeatmapBlock
            title={t("commercial.businessLineOpenSection")}
            subtitle={t("commercial.businessLineHeatmapSubtitle")}
            exportFilename="commercial-business-line-open"
            csvFilename="commercial-business-line-open.csv"
            matrix={openHeatmap}
            rows={openRows}
            columns={openColumns}
          />
        ) : null}
        {hasClosed ? (
          <HeatmapBlock
            title={t("commercial.businessLineClosedSection")}
            subtitle={t("commercial.businessLineHeatmapSubtitle")}
            exportFilename="commercial-business-line-closed"
            csvFilename="commercial-business-line-closed.csv"
            matrix={closedHeatmap}
            rows={closedRows}
            columns={closedColumns}
          />
        ) : null}
        {!loading && !error && !hasOpen && !hasClosed ? (
          <p className="py-6 text-center text-sm text-quick-gray-light">{t("commercial.noTableData")}</p>
        ) : null}
      </div>
    </div>
  );
}

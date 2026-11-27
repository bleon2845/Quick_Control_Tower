"use client";

import { useCallback } from "react";
import KpiAgGridTablePanel from "@/features/customer-kpi/components/KpiAgGridTablePanel";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import type { KpiDetailPage, KpiFilterState } from "@/types/kpi";

type LazyDetailTableProps = {
  title: string;
  downloadFilename: string;
  totalRows: number;
  filters: KpiFilterState;
  fetchPage: (
    filters: KpiFilterState,
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<KpiDetailPage>;
};

const PAGE_SIZE = 100;

export default function LazyDetailTable({
  title,
  downloadFilename,
  totalRows,
  filters,
  fetchPage,
}: LazyDetailTableProps) {
  const loadPage = useCallback(
    (page: number, pageSize: number, signal: AbortSignal) =>
      fetchPage(filters, page, pageSize, signal),
    [fetchPage, filters],
  );

  const fetchAllForExport = useCallback(
    (signal: AbortSignal) =>
      fetchAllTablePages(
        totalRows,
        (page, pageSize, exportSignal) => fetchPage(filters, page, pageSize, exportSignal),
        signal,
      ),
    [fetchPage, filters, totalRows],
  );

  return (
    <KpiAgGridTablePanel
      title={title}
      downloadFilename={downloadFilename}
      totalRows={totalRows}
      pageSize={PAGE_SIZE}
      reloadKey={`${filters.year}|${filters.month}|${filters.period}|${filters.client}`}
      fetchPage={loadPage}
      fetchAllForExport={fetchAllForExport}
    />
  );
}

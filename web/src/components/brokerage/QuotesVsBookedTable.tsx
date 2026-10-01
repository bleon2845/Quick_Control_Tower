"use client";

import { useCallback, useEffect, useState } from "react";
import FinanceGrid from "@/components/finance/FinanceGrid";
import FinanceTablePanel from "@/components/finance/FinanceTablePanel";
import { apiGetBrokerageQuotes, type QuotesVsBookedPage } from "@/lib/api";
import { formatUsd } from "@/components/finance/FinanceMetricCard";
import { formatNumber } from "@/lib/kpiFormat";
import type { BrokerageFilterState } from "@/types/brokerage";

const PAGE_SIZE = 100;

function toGridRows(page: QuotesVsBookedPage | null): Record<string, unknown>[] {
  return (page?.rows ?? []).map((row) => ({
    Date: row.quoteDate || "—",
    "Quote #": row.quoteNumber || "—",
    "Cost Quote ID": row.costQuoteId ?? "—",
    Origin: row.originZip || "—",
    Destination: row.destinationZip || "—",
    Pieces: row.pieces || "—",
    Weight: row.weight == null ? "—" : formatNumber(row.weight),
    UOM: row.uom || "—",
    Vendor: row.vendor || "—",
    SCAC: row.scac || "—",
    "Quote Total": row.quoteTotal == null ? "—" : formatUsd(row.quoteTotal),
    Line: row.line || "—",
    "Sales Rep": row.salesRep || "—",
    Booked: row.booked ? "Yes" : "No",
    "BOL #": row.bolNumbers || "—",
  }));
}

type QuotesVsBookedTableProps = {
  filters: BrokerageFilterState;
};

/** Loaded only when opened, one page at a time, so Transport is not blocked by thousands of quotes. */
export default function QuotesVsBookedTable({ filters }: QuotesVsBookedTableProps) {
  const [open, setOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<QuotesVsBookedPage | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPage = useCallback(
    async (targetPage: number, signal: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const next = await apiGetBrokerageQuotes(filters, targetPage, PAGE_SIZE, signal);
        setData(next);
        setPage(next.page);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : "Failed to load quotes");
      } finally {
        setLoading(false);
      }
    },
    [filters],
  );

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    void loadPage(1, controller.signal);
    return () => controller.abort();
  }, [open, loadPage]);

  const rows = toGridRows(data);
  const columns = rows[0] ? Object.keys(rows[0]) : [];
  const title = data
    ? `Quotes vs booked (${data.booked}/${data.quoted} booked)`
    : "Quotes vs booked";

  return (
    <FinanceTablePanel
      title={title}
      totalRows={data?.totalRows ?? 0}
      rows={rows}
      columns={columns}
      downloadFilename="transport-quotes-vs-booked.csv"
      open={open}
      onToggle={() => setOpen((value) => !value)}
      loading={loading}
      error={error}
    >
      {rows.length > 0 && (
        <>
          <FinanceGrid rows={rows} columns={columns} emptyLabel="No quotes for the selected month." />
          {(data?.totalPages ?? 0) > 1 && (
            <div className="finance-grid-pagination">
              <span>
                Page {page} of {data?.totalPages}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1 || loading}
                  onClick={() => loadPage(page - 1, new AbortController().signal)}
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={page >= (data?.totalPages ?? 1) || loading}
                  onClick={() => loadPage(page + 1, new AbortController().signal)}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </FinanceTablePanel>
  );
}

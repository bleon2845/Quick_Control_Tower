"use client";

import { useCallback, useEffect, useState } from "react";
import { Sigma } from "lucide-react";
import FinanceGrid from "@/components/finance/FinanceGrid";
import FinanceTablePanel from "@/components/finance/FinanceTablePanel";
import FinanceMetricCard, {
  FinanceMetricCardRow,
  avgGrowthLabel,
  formatUsd,
} from "@/components/finance/FinanceMetricCard";
import { blIcon } from "@/components/finance/financeIcons";
import { SectionTitle } from "@/components/kpi/KpiCard";
import TransportFreightQuotes from "@/components/brokerage/TransportFreightQuotes";
import TransportQuotesMethodologyNotice from "@/components/brokerage/TransportQuotesMethodologyNotice";
import { accentToStatus } from "@/lib/financeStatus";
import {
  apiGetBrokerageQuotesPanel,
  type TransportQuotesPanel,
  type TransportQuotesTableRow,
} from "@/lib/api";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import { formatNumber } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { BrokerageFilterState } from "@/types/brokerage";

const PAGE_SIZE = 100;

function rankingStatusLabel(
  accentColor: string | undefined,
  t: (key: string) => string,
): string | undefined {
  const status = accentToStatus(accentColor);
  if (status === "pos") return t("finance.statusHighest");
  if (status === "mid") return t("finance.statusMid");
  if (status === "neg") return t("finance.statusLowest");
  return undefined;
}

function quoteRowsToGrid(rows: TransportQuotesTableRow[]): Record<string, unknown>[] {
  return rows.map((row) => ({
    Source: row.dataOrigin || "—",
    Line: row.line || "—",
    Quote: row.quoteId || "—",
    Status: row.status || "—",
    "Service Numb": row.serviceNumber || "—",
    Value: row.quoteValue == null ? "—" : formatUsd(row.quoteValue),
    Date: row.quoteDate || "—",
    "Origin City": row.originCity || row.origin || "—",
    "Origin State": row.originState || "—",
    "Origin ZIP": row.originZip || "—",
    "Dest City": row.destinationCity || row.destination || "—",
    "Dest State": row.destinationState || "—",
    "Dest ZIP": row.destinationZip || "—",
    Pieces: row.pieces || "—",
    Weight: row.weight == null ? "—" : formatNumber(row.weight),
    Responsible: row.responsible || "—",
    Client: row.client || "—",
  }));
}

function toGridRows(panel: TransportQuotesPanel | null): Record<string, unknown>[] {
  return quoteRowsToGrid(panel?.table.rows ?? []);
}

type TransportQuotesTabProps = {
  filters: BrokerageFilterState;
};

/** Quotes tab: Primus LTL/FTL + QuickApp Dedicated/Transfer/Drayage cards and unified table. */
export default function TransportQuotesTab({ filters }: TransportQuotesTabProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(true);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<TransportQuotesPanel | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (targetPage: number, signal: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const next = await apiGetBrokerageQuotesPanel(filters, targetPage, PAGE_SIZE, signal);
        setData(next);
        setPage(next.table.page);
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
    const controller = new AbortController();
    void load(1, controller.signal);
    return () => controller.abort();
  }, [load]);

  const rows = toGridRows(data);
  const columns = rows[0] ? Object.keys(rows[0]) : [];
  const totalPages = data?.table.totalPages ?? 0;
  const totalRows = data?.table.totalRows ?? 0;

  const fetchAllRowsForExport = useCallback(
    (signal: AbortSignal) =>
      fetchAllTablePages(
        totalRows,
        async (exportPage, pageSize, exportSignal) => {
          const panel = await apiGetBrokerageQuotesPanel(
            filters,
            exportPage,
            pageSize,
            exportSignal,
          );
          return { rows: quoteRowsToGrid(panel.table.rows) };
        },
        signal,
      ),
    [filters, totalRows],
  );

  return (
    <div className="space-y-4">
      <TransportFreightQuotes embedded />
      <TransportQuotesMethodologyNotice />
      <SectionTitle>{t("brokerage.quotes.cardsTitle")}</SectionTitle>
      <FinanceMetricCardRow>
        {(data?.cards ?? []).map((card) => {
          const isTotal = card.line === "TOTAL";
          return (
            <FinanceMetricCard
              key={`${card.source}-${card.line}`}
              compact
              title={card.label}
              value={formatUsd(card.value)}
              accentColor={card.accentColor}
              icon={isTotal ? Sigma : blIcon(card.line)}
              statusLabel={isTotal ? undefined : rankingStatusLabel(card.accentColor, t)}
              subtitle={`${formatNumber(card.quoteCount)} ${t("brokerage.quotes.quoteCount")}`}
              lines={[
                `${(card.sharePct ?? 0).toFixed(1)}%`,
                avgGrowthLabel(card.avgPriorMonthPct),
              ]}
            />
          );
        })}
      </FinanceMetricCardRow>

      <FinanceTablePanel
        title={t("brokerage.quotes.tableTitle")}
        totalRows={totalRows}
        rows={rows}
        columns={columns}
        downloadFilename="transport-quotes.csv"
        fetchAllRowsForExport={fetchAllRowsForExport}
        open={open}
        onToggle={() => setOpen((value) => !value)}
        loading={loading}
        error={error}
      >
        {rows.length > 0 && (
          <>
            <FinanceGrid rows={rows} columns={columns} emptyLabel="No quotes for the selected month." />
            {totalPages > 1 && (
              <div className="finance-grid-pagination">
                <span>
                  Page {page} of {totalPages}
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={page <= 1 || loading}
                    onClick={() => void load(page - 1, new AbortController().signal)}
                  >
                    Prev
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages || loading}
                    onClick={() => void load(page + 1, new AbortController().signal)}
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </FinanceTablePanel>
    </div>
  );
}

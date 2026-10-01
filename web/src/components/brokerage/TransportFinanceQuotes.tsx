"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import LazyFinanceTable from "@/components/finance/LazyFinanceTable";
import FinanceMetricCard, { FinanceMetricCardRow } from "@/components/finance/FinanceMetricCard";
import { quotesWonHistoryOption } from "@/components/finance/charts/options";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { apiGetFinanceQuotesPanel, apiGetFinanceTable } from "@/lib/api";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceDashboard, FinanceFilterState, FinanceTableKey } from "@/types/finance";

type TransportFinanceQuotesProps = {
  year: number;
  month: number;
};

/** Quotes cards, WON history chart, and Quotes by BL table moved from Finances. */
export default function TransportFinanceQuotes({ year, month }: TransportFinanceQuotesProps) {
  const { t } = useTranslation();
  const [data, setData] = useState<
    Pick<FinanceDashboard, "quotesCards" | "quotesWonHistory" | "quotesMeta"> | null
  >(null);

  const filters = useMemo<FinanceFilterState>(
    () => ({
      year,
      month,
      businessLine: "All",
      bdm: "All",
      customer: "All",
    }),
    [year, month],
  );

  useEffect(() => {
    const controller = new AbortController();
    void apiGetFinanceQuotesPanel(year, month, controller.signal)
      .then(setData)
      .catch(() => {
        if (!controller.signal.aborted) setData(null);
      });
    return () => controller.abort();
  }, [year, month]);

  const quotesOption = useMemo(
    () =>
      data?.quotesWonHistory?.periods.length
        ? quotesWonHistoryOption(data.quotesWonHistory)
        : null,
    [data?.quotesWonHistory],
  );

  const fetchTablePage = useCallback(
    (
      nextFilters: FinanceFilterState,
      table: FinanceTableKey,
      page: number,
      pageSize: number,
      signal: AbortSignal,
    ) => apiGetFinanceTable(null, nextFilters, table, page, pageSize, signal),
    [],
  );

  const hasCards = (data?.quotesCards?.length ?? 0) > 0;
  const hasTable = (data?.quotesMeta?.totalRows ?? 0) > 0;
  if (!data || (!hasCards && !quotesOption && !hasTable)) return null;

  return (
    <>
      <SectionTitle>{t("finance.quotes")}</SectionTitle>
      {hasCards && (
        <FinanceMetricCardRow>
          {data.quotesCards!.map((card) => (
            <FinanceMetricCard
              key={card.label}
              compact
              title={card.label}
              value={card.value}
              accentColor={card.accentColor}
              subtitle={card.subtitle}
            />
          ))}
        </FinanceMetricCardRow>
      )}
      <div className="mb-6">
        <ChartCard
          title="WON Quotes History"
          subtitle="Monthly WON count and invoice value (YTD)"
          height={380}
          exportFilename="finance-quotes-won"
          empty={!quotesOption}
          emptyMessage="No WON quotes history."
        >
          {quotesOption && (
            <LazyEChart option={quotesOption} height={380} skeletonVariant="combo" />
          )}
        </ChartCard>
      </div>
      {hasTable && (
        <LazyFinanceTable
          title="Quotes by BL (YTD growth)"
          totalRows={data.quotesMeta!.totalRows}
          filters={filters}
          table="quotes"
          fetchPage={fetchTablePage}
        />
      )}
    </>
  );
}

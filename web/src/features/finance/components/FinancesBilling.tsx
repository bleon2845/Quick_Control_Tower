"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatRelativeTime } from "@/lib/formatRelativeTime";
import {
  apiGetFinanceMeta,
  apiGetFinanceTable,
  apiGetFinanceTablesMeta,
  apiGetFinanceWarehouseBilling,
  apiInvalidateFinanceCache,
} from "@/lib/api";
import { defaultFinanceFilters } from "@/features/finance/hooks/use-finance-dashboard";
import { Button } from "@/shared/ui/button";
import { PageHeader } from "@/shared/ui/page-header";
import { RefreshIndicator } from "@/shared/ui/refresh-indicator";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import type { FinanceFilterState, FinanceTableKey } from "@/types/finance";
import { BillingGuide } from "@/features/finance/components/BillingGuide";
import { BillingOrderTables } from "@/features/finance/components/BillingOrderTables";
import { BillingTariffSummary } from "@/features/finance/components/BillingTariffSummary";
import { FinanceFiltersBar } from "@/features/finance/components/FinanceFiltersBar";
import { WarehouseBillingBlock } from "@/features/finance/components/WarehouseBillingBlock";

const DEBOUNCE_MS = 450;
const STALE_TIME_MS = 60_000;

export default function FinancesBilling() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [filtersOpen, setFiltersOpen] = useState(true);
  const [filters, setFilters] = useState<FinanceFilterState | null>(null);
  const [appliedFilters, setAppliedFilters] = useState<FinanceFilterState | null>(null);

  const metaQuery = useQuery({
    queryKey: ["finance", "meta"],
    enabled: !authLoading && isAuthenticated,
    queryFn: () => apiGetFinanceMeta(),
    staleTime: 120_000,
  });
  const meta = metaQuery.data ?? null;

  useEffect(() => {
    if (meta && filters === null) {
      const initial = defaultFinanceFilters(meta);
      setFilters(initial);
      setAppliedFilters(initial);
    }
  }, [meta, filters]);

  useEffect(() => {
    if (!filters) return;
    const timer = window.setTimeout(() => setAppliedFilters(filters), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [filters]);

  const enabled = !authLoading && isAuthenticated && appliedFilters !== null;
  const billingQuery = useQuery({
    queryKey: ["finance", "warehouse-billing", appliedFilters],
    enabled,
    staleTime: STALE_TIME_MS,
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) => apiGetFinanceWarehouseBilling(null, appliedFilters!, signal),
  });
  const tablesMetaQuery = useQuery({
    queryKey: ["finance", "tables-meta", appliedFilters],
    enabled,
    staleTime: STALE_TIME_MS,
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) => apiGetFinanceTablesMeta(null, appliedFilters!, signal),
  });

  const handleFilterChange = useCallback((next: Partial<FinanceFilterState>) => {
    setFilters((prev) => (prev ? { ...prev, ...next } : prev));
  }, []);

  const refresh = useCallback(async () => {
    if (isAuthenticated) await apiInvalidateFinanceCache();
    await queryClient.invalidateQueries({ queryKey: ["finance"] });
  }, [isAuthenticated, queryClient]);

  const fetchTablePage = useCallback(
    (f: FinanceFilterState, table: FinanceTableKey, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetFinanceTable(null, f, table, page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const clientOptions = useMemo(() => {
    const fromApi = billingQuery.data?.clients ?? [];
    const base = fromApi.length ? fromApi : ["All"];
    const current = filters?.warehouseClient ?? "All";
    return base.includes(current) ? base : [current, ...base];
  }, [billingQuery.data?.clients, filters?.warehouseClient]);

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const currentFilters = filters ?? defaultFinanceFilters(meta);
  const currentApplied = appliedFilters ?? defaultFinanceFilters(meta);
  const loading = Boolean(enabled && billingQuery.isLoading && !billingQuery.isPlaceholderData);
  const refreshing = billingQuery.isFetching && !billingQuery.isLoading;
  const error = billingQuery.error instanceof Error ? billingQuery.error.message : metaQuery.error instanceof Error ? metaQuery.error.message : null;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("finance.billingTitle")}
        subtitle={t("finance.billingSubtitle")}
        dataAsOfLabel={billingQuery.dataUpdatedAt ? t("platformChrome.dataAsOf") : undefined}
        dataAsOf={billingQuery.dataUpdatedAt ? formatRelativeTime(billingQuery.dataUpdatedAt) : undefined}
        actions={
          <Button variant="secondary" busy={loading || refreshing} onClick={() => void refresh()} aria-label={t("finance.board.refresh")}>
            {t("finance.board.refresh")}
          </Button>
        }
      />
      <FinanceFiltersBar
        meta={meta}
        year={currentFilters.year}
        month={currentFilters.month}
        businessLine={currentFilters.businessLine}
        showBusinessLine={false}
        client={currentFilters.warehouseClient ?? "All"}
        clientOptions={clientOptions}
        open={filtersOpen}
        onOpenChange={setFiltersOpen}
        onChange={handleFilterChange}
        status={meta ? (meta.warehouseDataStatus ?? "") : ""}
      />
      <BillingGuide />
      {refreshing ? <RefreshIndicator phase="tables_meta" label={t("finance.board.recalculating")} /> : null}
      {loading && !billingQuery.data ? <BlockSkeleton /> : null}
      {error ? (
        <ErrorState title={t("finance.board.tableErrorTitle")} detail={error} retryLabel={t("finance.board.retry")} onRetry={() => void billingQuery.refetch()} />
      ) : null}
      {billingQuery.data && !billingQuery.data.visible ? (
        <EmptyState title={t("finance.billingHiddenHint")} detail={t("finance.board.emptyDetail")} />
      ) : null}
      {billingQuery.data?.visible ? (
        <WarehouseBillingBlock
          data={{
            warehouseBilling: billingQuery.data,
            warehouseAsnPalletsMeta: tablesMetaQuery.data?.warehouseAsnPalletsMeta,
            warehouseStorageLocationsMeta: tablesMetaQuery.data?.warehouseStorageLocationsMeta,
            warehouseOutboundOrdersMeta: tablesMetaQuery.data?.warehouseOutboundOrdersMeta,
          }}
          filters={currentApplied}
          chartsReady
          fetchPage={fetchTablePage}
        />
      ) : null}
      <BillingTariffSummary year={currentApplied.year} month={currentApplied.month} client={currentApplied.warehouseClient} />
      <BillingOrderTables year={currentApplied.year} month={currentApplied.month} client={currentApplied.warehouseClient} />
    </div>
  );
}

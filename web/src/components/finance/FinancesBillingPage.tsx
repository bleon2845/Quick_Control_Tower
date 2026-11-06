"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import BillingInboundGuide from "@/components/finance/BillingInboundGuide";
import FinanceFiltersPanel from "@/components/finance/FinanceFiltersPanel";
import BillingTariffSummary from "@/components/finance/BillingTariffSummary";
import InboundAsnBilling from "@/components/finance/InboundAsnBilling";
import OutboundOrderBilling from "@/components/finance/OutboundOrderBilling";
import WarehouseBillingSection from "@/components/finance/WarehouseBillingSection";
import { useAuth } from "@/context/AuthContext";
import { defaultFinanceFilters } from "@/hooks/useFinanceProgressiveDashboard";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  apiGetFinanceMeta,
  apiGetFinanceTable,
  apiGetFinanceTablesMeta,
  apiGetFinanceWarehouseBilling,
  apiInvalidateFinanceCache,
} from "@/lib/api";
import type { FinanceDashboard, FinanceFilterState, FinanceTableKey } from "@/types/finance";

const DEBOUNCE_MS = 450;
const STALE_TIME_MS = 60_000;

export default function FinancesBillingPage() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const queryClient = useQueryClient();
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
    (
      f: FinanceFilterState,
      table: FinanceTableKey,
      page: number,
      pageSize: number,
      signal: AbortSignal,
    ) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetFinanceTable(null, f, table, page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const data = useMemo((): Pick<
    FinanceDashboard,
    | "warehouseBilling"
    | "warehouseAsnPalletsMeta"
    | "warehouseStorageLocationsMeta"
    | "warehouseOutboundOrdersMeta"
  > => {
    return {
      warehouseBilling: billingQuery.data,
      warehouseAsnPalletsMeta: tablesMetaQuery.data?.warehouseAsnPalletsMeta,
      warehouseStorageLocationsMeta: tablesMetaQuery.data?.warehouseStorageLocationsMeta,
      warehouseOutboundOrdersMeta: tablesMetaQuery.data?.warehouseOutboundOrdersMeta,
    };
  }, [billingQuery.data, tablesMetaQuery.data]);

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
  const error =
    billingQuery.error instanceof Error
      ? billingQuery.error.message
      : metaQuery.error instanceof Error
        ? metaQuery.error.message
        : null;

  return (
    <>
      <FinanceFiltersPanel
        meta={meta}
        year={currentFilters.year}
        month={currentFilters.month}
        businessLine={currentFilters.businessLine}
        showBusinessLine={false}
        client={currentFilters.warehouseClient ?? "All"}
        clientOptions={clientOptions}
        statusText={meta ? (meta.warehouseDataStatus ?? "") : ""}
        onChange={handleFilterChange}
        onRefresh={refresh}
        loading={loading || refreshing}
        updatedAt={billingQuery.dataUpdatedAt || undefined}
      />

      <BillingInboundGuide />

      {loading && !billingQuery.data && (
        <div className="flex h-48 items-center justify-center">
          <div
            className="h-8 w-8 animate-spin rounded-full border-2 border-t-transparent"
            style={{
              borderColor: "var(--finance-spinner-border, #FDD402)",
              borderTopColor: "transparent",
            }}
          />
        </div>
      )}

      {error && (
        <div className="finance-error glass-card mb-4 border-red-400/30 p-4 text-red-300">{error}</div>
      )}

      {billingQuery.data && !billingQuery.data.visible && (
        <div className="finance-empty glass-card p-6 text-quick-gray-light">
          {t("finance.billingHiddenHint")}
        </div>
      )}

      {billingQuery.data?.visible ? (
        <WarehouseBillingSection
          data={data}
          filters={currentApplied}
          chartsReady
          updatedAt={billingQuery.dataUpdatedAt || undefined}
          refreshing={refreshing}
          onRefresh={refresh}
          fetchPage={fetchTablePage}
          showTitle
        />
      ) : null}

      {currentApplied ? (
        <BillingTariffSummary
          year={currentApplied.year}
          month={currentApplied.month}
          client={currentApplied.warehouseClient}
        />
      ) : null}

      {currentApplied ? (
        <InboundAsnBilling
          year={currentApplied.year}
          month={currentApplied.month}
          client={currentApplied.warehouseClient}
        />
      ) : null}

      {currentApplied ? (
        <OutboundOrderBilling
          year={currentApplied.year}
          month={currentApplied.month}
          client={currentApplied.warehouseClient}
        />
      ) : null}
    </>
  );
}

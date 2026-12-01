"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import InFullSettingsSection from "@/features/customer-kpi/components/InFullSettingsSection";
import KpiFiltersBar from "@/features/customer-kpi/components/KpiFiltersPanel";
import OnTimeSettingsSection from "@/features/customer-kpi/components/OnTimeSettingsSection";
import KpiModuleFrame from "@/features/customer-kpi/components/KpiModuleFrame";
import { useAuth } from "@/context/AuthContext";
import { defaultKpiFilters } from "@/features/customer-kpi/hooks/useKpiProgressiveDashboard";
import { kpiSettingsFiltersReady } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useQuery } from "@tanstack/react-query";
import { apiGetInboundMeta, apiGetOutboundMeta } from "@/features/customer-kpi/api";
import type { KpiFilterState, KpiMeta } from "@/types/kpi";

type SettingsTab = "outbound-on-time" | "outbound-in-full" | "inbound-on-time";

const TABS: Array<{ id: SettingsTab; labelKey: string }> = [
  { id: "outbound-on-time", labelKey: "kpi.settings.tabs.outboundOnTime" },
  { id: "outbound-in-full", labelKey: "kpi.settings.tabs.outboundInFull" },
  { id: "inbound-on-time", labelKey: "kpi.settings.tabs.inboundOnTime" },
];

function mergeClientMeta(outbound?: KpiMeta, inbound?: KpiMeta): KpiMeta | undefined {
  if (!outbound && !inbound) return outbound;
  const seen = new Set<string>(["All"]);
  const rest: string[] = [];
  for (const list of [outbound?.clients, inbound?.clients]) {
    for (const raw of list ?? []) {
      const client = String(raw).trim();
      if (!client || seen.has(client)) continue;
      seen.add(client);
      rest.push(client);
    }
  }
  rest.sort((a, b) => a.localeCompare(b));
  return {
    refreshToken: outbound?.refreshToken || inbound?.refreshToken || "",
    clients: ["All", ...rest],
    canSelectDataSource: Boolean(outbound?.canSelectDataSource || inbound?.canSelectDataSource),
    defaultDataSource: outbound?.defaultDataSource ?? inbound?.defaultDataSource ?? "postgresql",
    lastSync: outbound?.lastSync ?? inbound?.lastSync ?? null,
  };
}

export default function CustomerKpiSettingsPage() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const [tab, setTab] = useState<SettingsTab>("outbound-in-full");
  const [filters, setFilters] = useState<KpiFilterState>(() => defaultKpiFilters());
  const [refreshNonce, setRefreshNonce] = useState(0);

  const isCompanyAdmin = user?.profile?.name === "company_admin";
  const filtersReady = kpiSettingsFiltersReady(filters);

  useEffect(() => {
    if (!authLoading && user && !isCompanyAdmin) {
      router.replace(
        user.userType === "client" ? "/platform/customer-kpi/inbound" : "/platform",
      );
    }
  }, [authLoading, isCompanyAdmin, router, user]);

  const outboundMetaQuery = useQuery({
    queryKey: ["kpi-settings", "outbound-meta"],
    enabled: isAuthenticated && isCompanyAdmin,
    queryFn: () => apiGetOutboundMeta(),
  });
  const inboundMetaQuery = useQuery({
    queryKey: ["kpi-settings", "inbound-meta"],
    enabled: isAuthenticated && isCompanyAdmin,
    queryFn: () => apiGetInboundMeta(),
  });

  const meta = useMemo(
    () => mergeClientMeta(outboundMetaQuery.data, inboundMetaQuery.data),
    [inboundMetaQuery.data, outboundMetaQuery.data],
  );
  const metaLoading = outboundMetaQuery.isFetching || inboundMetaQuery.isFetching;

  if (authLoading || !user || !isCompanyAdmin) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-cabina-t1" />
      </div>
    );
  }

  return (
    <KpiModuleFrame titleKey="kpi.settings.title" subtitleKey="kpi.settings.subtitle">
      <KpiFiltersBar
        filters={filters}
        meta={meta}
        onChange={(next) => setFilters((current) => ({ ...current, ...next }))}
        onRefresh={() => setRefreshNonce((value) => value + 1)}
        loading={metaLoading}
      />

      <div className="mb-6 border-b border-cabina-b1" role="tablist" aria-label={t("kpi.settings.title")}>
        <div className="flex flex-wrap gap-1">
          {TABS.map((item) => {
            const selected = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => setTab(item.id)}
                className={`-mb-px border-b-2 px-4 py-2.5 text-sm font-semibold transition ${
                  selected
                    ? "border-cabina-t1 text-cabina-t1"
                    : "border-transparent text-cabina-t3 hover:text-cabina-t1"
                }`}
              >
                {t(item.labelKey)}
              </button>
            );
          })}
        </div>
      </div>

      {tab === "outbound-on-time" ? (
        <OnTimeSettingsSection
          stream="outbound"
          filters={filters}
          filtersReady={filtersReady}
          refreshNonce={refreshNonce}
        />
      ) : null}
      {tab === "outbound-in-full" && isAuthenticated ? (
        <InFullSettingsSection filters={filters} filtersReady={filtersReady} />
      ) : null}
      {tab === "inbound-on-time" ? (
        <OnTimeSettingsSection
          stream="inbound"
          filters={filters}
          filtersReady={filtersReady}
          refreshNonce={refreshNonce}
        />
      ) : null}
    </KpiModuleFrame>
  );
}

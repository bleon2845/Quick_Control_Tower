"use client";

import { useEffect, useMemo, useState } from "react";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { monthlyManagementOption } from "@/components/commercial/charts/options";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { CommercialMonthlyManagementChart } from "@/types/commercial";

type Props = {
  data?: CommercialMonthlyManagementChart | null;
};

export default function MonthlyManagementSection({ data }: Props) {
  const { t } = useTranslation();
  const owners = data?.owners ?? [];
  const [selectedOwner, setSelectedOwner] = useState("");

  useEffect(() => {
    if (!owners.length) {
      setSelectedOwner("");
      return;
    }
    setSelectedOwner((prev) =>
      prev && owners.some((o) => o.name === prev) ? prev : owners[0].name,
    );
  }, [owners]);

  const owner = useMemo(
    () => owners.find((o) => o.name === selectedOwner) ?? owners[0] ?? null,
    [owners, selectedOwner],
  );

  const periodLabels = data?.periodLabels?.length
    ? data.periodLabels
    : (data?.periods ?? []);

  const chartOption = useMemo(
    () =>
      owner
        ? monthlyManagementOption(
            owner,
            periodLabels,
            data?.targetPerOwner ?? 20,
            {
              created: t("commercial.monthlyManagement.created"),
              closed: t("commercial.monthlyManagement.closed"),
              target: t("commercial.monthlyManagement.target"),
              wonPct: t("commercial.monthlyManagement.wonPct"),
            },
          )
        : null,
    [owner, periodLabels, data?.targetPerOwner, t],
  );

  if (!owners.length) {
    return (
      <div className="mb-6">
        <SectionTitle>{t("commercial.monthlyManagement.title")}</SectionTitle>
        <p className="text-sm text-quick-gray-light">
          {t("commercial.monthlyManagement.empty")}
        </p>
      </div>
    );
  }

  return (
    <div className="mb-6">
      <SectionTitle>{t("commercial.monthlyManagement.title")}</SectionTitle>

      <ChartCard
        title={t("commercial.monthlyManagement.chartTitle")}
        exportFilename="commercial-monthly-management"
        height={380}
        headerExtra={
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
              {t("commercial.monthlyManagement.commercialFilter")}
            </label>
            <select
              value={selectedOwner}
              onChange={(e) => setSelectedOwner(e.target.value)}
              className="min-w-[160px] rounded-lg border border-white/10 bg-quick-black/60 px-3 py-1.5 text-sm text-white"
            >
              {owners.map((o) => (
                <option key={o.name} value={o.name}>
                  {o.name}
                </option>
              ))}
            </select>
          </div>
        }
      >
        {owner ? (
          <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2 px-1">
            <div>
              <p className="text-sm font-semibold text-white">{owner.name}</p>
              <p className="text-xs text-quick-gray-light">
                {formatNumber(owner.createdTotal)} {t("commercial.monthlyManagement.createdShort")}{" "}
                · {formatNumber(owner.closedTotal)} {t("commercial.monthlyManagement.closedShort")}
              </p>
            </div>
            <p className="text-sm font-semibold text-quick-yellow">
              {formatPct(owner.conversionPct)} {t("commercial.monthlyManagement.conv")}
            </p>
          </div>
        ) : null}
        {chartOption ? (
          <LazyEChart option={chartOption} height={320} skeletonVariant="line" />
        ) : (
          <p className="py-8 text-center text-sm text-quick-gray-light">
            {t("commercial.noChartData")}
          </p>
        )}
      </ChartCard>
    </div>
  );
}

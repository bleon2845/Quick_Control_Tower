"use client";

import { useEffect, useMemo, useState } from "react";
import { monthlyManagementOption } from "@/features/commercial/charts/options";
import { CommercialChartPanel } from "@/features/commercial/components/CommercialChart";
import { SectionTitle } from "@/shared/ui/section-title";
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
            data?.targetPerOwner,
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
        <SectionTitle title={t("commercial.monthlyManagement.title")} />
        <p className="text-sm text-cabina-t2">
          {t("commercial.monthlyManagement.empty")}
        </p>
      </div>
    );
  }

  return (
    <div className="mb-6">
      <SectionTitle title={t("commercial.monthlyManagement.title")} />

      <CommercialChartPanel
        title={t("commercial.monthlyManagement.chartTitle")}
        exportFilename="commercial-monthly-management"
        height={320}
        option={chartOption}
        emptyMessage={t("commercial.noChartData")}
        label={t("commercial.monthlyManagement.chartTitle")}
        extra={
          <label className="text-[12px] font-semibold text-cabina-t2">
            {t("commercial.monthlyManagement.commercialFilter")}
            <select
              value={selectedOwner}
              onChange={(e) => setSelectedOwner(e.target.value)}
              className="ml-2 h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1"
            >
              {owners.map((o) => (
                <option key={o.name} value={o.name}>
                  {o.name}
                </option>
              ))}
            </select>
          </label>
        }
        preface={
          owner ? (
            <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
              <div>
                <p className="text-[13px] font-semibold text-cabina-t1">{owner.name}</p>
                <p className="text-[12px] text-cabina-t2">
                  {formatNumber(owner.createdTotal)} {t("commercial.monthlyManagement.createdShort")}{" "}
                  · {formatNumber(owner.closedTotal)} {t("commercial.monthlyManagement.closedShort")}
                </p>
              </div>
              {owner.annualWonPct != null ? (
                <p className="text-[13px] font-semibold text-cabina-y-ink">
                  {formatPct(owner.annualWonPct)} {t("commercial.monthlyManagement.annualWonPct")}
                </p>
              ) : null}
            </div>
          ) : null
        }
      />
    </div>
  );
}

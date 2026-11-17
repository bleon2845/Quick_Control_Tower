"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import InFullSettingsSection from "@/components/kpi/InFullSettingsSection";
import OnTimeSettingsSection from "@/components/kpi/OnTimeSettingsSection";
import KpiModuleFrame from "@/components/platform/KpiModuleFrame";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";

type SettingsTab = "outbound-on-time" | "outbound-in-full" | "inbound-on-time";

const TABS: Array<{ id: SettingsTab; labelKey: string }> = [
  { id: "outbound-on-time", labelKey: "kpi.settings.tabs.outboundOnTime" },
  { id: "outbound-in-full", labelKey: "kpi.settings.tabs.outboundInFull" },
  { id: "inbound-on-time", labelKey: "kpi.settings.tabs.inboundOnTime" },
];

export default function CustomerKpiSettingsPage() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const [tab, setTab] = useState<SettingsTab>("outbound-in-full");

  const isCompany = user?.userType === "company";

  useEffect(() => {
    if (!authLoading && user && !isCompany) {
      router.replace("/platform/customer-kpi/inbound");
    }
  }, [authLoading, isCompany, router, user]);

  if (authLoading || !user || !isCompany) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-ledger-ink" />
      </div>
    );
  }

  return (
    <KpiModuleFrame titleKey="kpi.settings.title" subtitleKey="kpi.settings.subtitle">
      <div className="mb-6 border-b border-ledger-rule" role="tablist" aria-label={t("kpi.settings.title")}>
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
                    ? "border-ledger-ink text-ledger-ink"
                    : "border-transparent text-ledger-ink-3 hover:text-ledger-ink"
                }`}
              >
                {t(item.labelKey)}
              </button>
            );
          })}
        </div>
      </div>

      {tab === "outbound-on-time" ? <OnTimeSettingsSection stream="outbound" /> : null}
      {tab === "outbound-in-full" && isAuthenticated ? <InFullSettingsSection /> : null}
      {tab === "inbound-on-time" ? <OnTimeSettingsSection stream="inbound" /> : null}
    </KpiModuleFrame>
  );
}

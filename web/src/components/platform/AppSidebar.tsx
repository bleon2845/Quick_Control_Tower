"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Container,
  DollarSign,
  Home,
  LineChart,
  Package,
  PackageOpen,
  ScanLine,
  Truck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";

type NavItem = {
  href: string;
  labelKey: string;
  icon: React.ComponentType<{ className?: string }>;
  disabled?: boolean;
};

const CUSTOMER_KPI_PATH = "/platform/customer-kpi";

const customerKpiItems: NavItem[] = [
  { href: `${CUSTOMER_KPI_PATH}/inbound`, labelKey: "sidebar.inbound", icon: PackageOpen },
  { href: `${CUSTOMER_KPI_PATH}/outbound`, labelKey: "sidebar.outbound", icon: Truck },
];

const companyItems: NavItem[] = [
  { href: "/platform", labelKey: "sidebar.home", icon: Home },
  ...customerKpiItems,
  { href: "/platform/containers", labelKey: "sidebar.containers", icon: Container, disabled: true },
  { href: "/platform/finances", labelKey: "sidebar.finances", icon: DollarSign, disabled: true },
  { href: "/platform/rates", labelKey: "sidebar.rates", icon: Package, disabled: true },
  { href: "/platform/inventory", labelKey: "sidebar.inventory", icon: ScanLine, disabled: true },
  { href: "/platform/commercial", labelKey: "sidebar.commercial", icon: BarChart3, disabled: true },
];

type SidebarProps = {
  collapsed: boolean;
  onToggleCollapse: () => void;
};

export default function Sidebar({ collapsed, onToggleCollapse }: SidebarProps) {
  const pathname = usePathname();
  const { t } = useTranslation();
  const { user } = useAuth();
  const isClient = user?.userType === "client";

  const kpiActive = pathname.startsWith(CUSTOMER_KPI_PATH);
  const [kpiOpen, setKpiOpen] = useState(kpiActive);

  useEffect(() => {
    if (kpiActive) setKpiOpen(true);
  }, [kpiActive]);

  const linkClass = (href: string, active: boolean, disabled?: boolean) => {
    const base =
      "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors";
    if (disabled) {
      return `${base} cursor-not-allowed text-quick-gray-light/40`;
    }
    if (active) {
      return `${base} bg-quick-yellow/15 text-quick-yellow border border-quick-yellow/25`;
    }
    return `${base} text-quick-gray-light hover:bg-white/5 hover:text-white`;
  };

  const renderCustomerKpiSection = () => (
    <div className="space-y-1">
      <button
        type="button"
        onClick={() => setKpiOpen((v) => !v)}
        className={`${linkClass(CUSTOMER_KPI_PATH, kpiActive)} w-full justify-between`}
      >
        <span className="flex items-center gap-3">
          <LineChart className="h-5 w-5 shrink-0 text-quick-yellow" />
          {!collapsed && <span>{t("sidebar.customerKpi")}</span>}
        </span>
        {!collapsed && (
          <ChevronDown
            className={`h-4 w-4 transition-transform ${kpiOpen ? "rotate-180" : ""}`}
          />
        )}
      </button>

      {kpiOpen && !collapsed && (
        <div className="ml-3 space-y-1 border-l border-quick-yellow/20 pl-3">
          {customerKpiItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={linkClass(item.href, active)}
                title={collapsed ? t(item.labelKey) : undefined}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{t(item.labelKey)}</span>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );

  const renderClientNav = () => (
    <nav className="flex flex-col gap-2 p-3">{renderCustomerKpiSection()}</nav>
  );

  const renderCompanyNav = () => (
    <nav className="flex flex-col gap-1 p-3">
      <Link
        href="/platform"
        className={linkClass("/platform", pathname === "/platform")}
        title={collapsed ? t("sidebar.home") : undefined}
      >
        <Home className="h-5 w-5 shrink-0 text-quick-yellow" />
        {!collapsed && <span>{t("sidebar.home")}</span>}
      </Link>

      {renderCustomerKpiSection()}

      {!collapsed && (
        <div className="my-2 border-t border-white/5 pt-2">
          <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light/60">
            {t("sidebar.comingSoon")}
          </p>
        </div>
      )}

      {companyItems.slice(3).map((item) => {
        const Icon = item.icon;
        return (
          <span
            key={item.href}
            className={linkClass(item.href, false, true)}
            title={t("sidebar.comingSoon")}
          >
            <Icon className="h-5 w-5 shrink-0" />
            {!collapsed && <span>{t(item.labelKey)}</span>}
          </span>
        );
      })}
    </nav>
  );

  return (
    <aside
      className={`flex h-full flex-col border-r border-white/5 bg-quick-gray-dark transition-all duration-200 ${
        collapsed ? "w-[68px]" : "w-60"
      }`}
    >
      <div className="flex h-14 items-center justify-between gap-2 border-b border-white/5 px-3 sm:h-16">
        <div className="flex min-w-0 items-center gap-2">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-quick-yellow">
            <LineChart className="h-4 w-4 text-quick-black" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="truncate font-display text-sm font-bold text-white">Quick</p>
              <p className="truncate font-display text-[10px] text-quick-yellow">Control Tower</p>
            </div>
          )}
        </div>
        {!collapsed && (
          <button
            type="button"
            onClick={onToggleCollapse}
            className="rounded-lg p-1.5 text-quick-gray-light transition hover:bg-white/5 hover:text-white"
            aria-label={t("sidebar.collapse")}
            title={t("sidebar.collapse")}
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
        )}
      </div>

      {isClient ? renderClientNav() : renderCompanyNav()}

      <div className="border-t border-white/5 px-2 py-2">
        <button
          type="button"
          onClick={onToggleCollapse}
          className="flex w-full items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs text-quick-gray-light transition hover:bg-white/5 hover:text-white"
          aria-label={collapsed ? t("sidebar.expand") : t("sidebar.collapse")}
          title={collapsed ? t("sidebar.expand") : t("sidebar.collapse")}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          {!collapsed && t("sidebar.collapse")}
        </button>
      </div>

      <div className="mt-auto border-t border-white/5 p-2">
        <button
          type="button"
          onClick={onToggleCollapse}
          className="flex w-full items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs text-quick-gray-light transition hover:bg-white/5 hover:text-white"
          aria-label={collapsed ? t("sidebar.expand") : t("sidebar.collapse")}
          title={collapsed ? t("sidebar.expand") : t("sidebar.collapse")}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          {!collapsed && t("sidebar.collapse")}
        </button>
      </div>
    </aside>
  );
}

"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  DollarSign,
  Home,
  LayoutDashboard,
  LineChart,
  Network,
  Package,
  PackageOpen,
  Settings,
  Truck,
  Users,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";

type NavItem = {
  href: string;
  labelKey: string;
  icon: React.ComponentType<{ className?: string }>;
  disabled?: boolean;
};

const CUSTOMER_KPI_PATH = "/platform/customer-kpi";
const OPERATIONAL_OVERVIEW_PATH = "/platform/operational-overview";
const FINANCES_PATH = "/platform/finances";
const COMMERCIAL_PATH = "/platform/commercial";
const BROKERAGE_PATH = "/platform/brokerage";
const RATES_PATH = "/platform/rates";
const SETTINGS_USERS_PATH = "/platform/settings/users";

const customerKpiItems: NavItem[] = [
  { href: `${CUSTOMER_KPI_PATH}/inbound`, labelKey: "sidebar.inbound", icon: PackageOpen },
  { href: `${CUSTOMER_KPI_PATH}/outbound`, labelKey: "sidebar.outbound", icon: Truck },
];

const financesItems: NavItem[] = [
  { href: `${FINANCES_PATH}/dashboard`, labelKey: "sidebar.financesDashboard", icon: LayoutDashboard },
  { href: `${FINANCES_PATH}/settings`, labelKey: "sidebar.financesSettings", icon: Settings },
];

const settingsItems: NavItem[] = [
  { href: SETTINGS_USERS_PATH, labelKey: "sidebar.settingsUsers", icon: Users },
];

type SidebarProps = {
  collapsed: boolean;
  onToggleCollapse: () => void;
};

export default function Sidebar({ collapsed, onToggleCollapse }: SidebarProps) {
  const pathname = usePathname();
  const { t } = useTranslation();
  const { user, hasPermission } = useAuth();
  const isClient = user?.userType === "client";
  const canManageUsers = hasPermission("users");

  const [pendingHref, setPendingHref] = useState<string | null>(null);
  const kpiActive = pendingHref?.startsWith(CUSTOMER_KPI_PATH) ?? pathname.startsWith(CUSTOMER_KPI_PATH);
  const operationalOverviewActive =
    pendingHref?.startsWith(OPERATIONAL_OVERVIEW_PATH) ??
    pathname.startsWith(OPERATIONAL_OVERVIEW_PATH);
  const financesActive = pendingHref?.startsWith(FINANCES_PATH) ?? pathname.startsWith(FINANCES_PATH);
  const commercialActive =
    pendingHref?.startsWith(COMMERCIAL_PATH) ?? pathname.startsWith(COMMERCIAL_PATH);
  const brokerageActive =
    pendingHref?.startsWith(BROKERAGE_PATH) ?? pathname.startsWith(BROKERAGE_PATH);
  const ratesActive = pendingHref?.startsWith(RATES_PATH) ?? pathname.startsWith(RATES_PATH);
  const settingsActive =
    pendingHref?.startsWith("/platform/settings") ?? pathname.startsWith("/platform/settings");
  const [kpiOpen, setKpiOpen] = useState(kpiActive);
  const [financesOpen, setFinancesOpen] = useState(financesActive);
  const [settingsOpen, setSettingsOpen] = useState(settingsActive);

  useEffect(() => {
    setPendingHref(null);
  }, [pathname]);

  useEffect(() => {
    if (pathname.startsWith(CUSTOMER_KPI_PATH)) setKpiOpen(true);
  }, [pathname]);

  useEffect(() => {
    if (pathname.startsWith(FINANCES_PATH)) setFinancesOpen(true);
  }, [pathname]);

  useEffect(() => {
    if (pathname.startsWith("/platform/settings")) setSettingsOpen(true);
  }, [pathname]);

  const isActive = useCallback(
    (href: string) => pendingHref === href || pathname === href,
    [pendingHref, pathname],
  );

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

  const renderExpandableSection = (
    path: string,
    labelKey: string,
    Icon: React.ComponentType<{ className?: string }>,
    open: boolean,
    setOpen: (fn: (v: boolean) => boolean) => void,
    active: boolean,
    items: NavItem[],
  ) => (
    <div className="space-y-1">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={`${linkClass(path, active)} w-full justify-between`}
      >
        <span className="flex items-center gap-3">
          <Icon className="h-5 w-5 shrink-0 text-quick-yellow" />
          {!collapsed && <span>{t(labelKey)}</span>}
        </span>
        {!collapsed && (
          <ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} />
        )}
      </button>

      {open && !collapsed && (
        <div className="ml-3 space-y-1 border-l border-quick-yellow/20 pl-3">
          {items.map((item) => {
            const ItemIcon = item.icon;
            const itemActive = isActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                prefetch
                onClick={() => setPendingHref(item.href)}
                className={linkClass(item.href, itemActive)}
                title={collapsed ? t(item.labelKey) : undefined}
              >
                <ItemIcon className="h-4 w-4 shrink-0" />
                <span>{t(item.labelKey)}</span>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );

  const renderClientNav = () => (
    <nav className="flex flex-col gap-2 p-3">
      {renderExpandableSection(
        CUSTOMER_KPI_PATH,
        "sidebar.customerKpi",
        LineChart,
        kpiOpen,
        setKpiOpen,
        kpiActive,
        customerKpiItems,
      )}
    </nav>
  );

  const renderCompanyNav = () => (
    <nav className="flex flex-col gap-1 p-3">
      <Link
        href="/platform"
        prefetch
        onClick={() => setPendingHref("/platform")}
        className={linkClass("/platform", isActive("/platform"))}
        title={collapsed ? t("sidebar.home") : undefined}
      >
        <Home className="h-5 w-5 shrink-0 text-quick-yellow" />
        {!collapsed && <span>{t("sidebar.home")}</span>}
      </Link>

      {renderExpandableSection(
        CUSTOMER_KPI_PATH,
        "sidebar.customerKpi",
        LineChart,
        kpiOpen,
        setKpiOpen,
        kpiActive,
        customerKpiItems,
      )}

      <Link
        href={OPERATIONAL_OVERVIEW_PATH}
        prefetch
        onClick={() => setPendingHref(OPERATIONAL_OVERVIEW_PATH)}
        className={linkClass(OPERATIONAL_OVERVIEW_PATH, operationalOverviewActive)}
        title={collapsed ? t("sidebar.operationalOverview") : undefined}
      >
        <ClipboardList className="h-5 w-5 shrink-0 text-quick-yellow" />
        {!collapsed && <span>{t("sidebar.operationalOverview")}</span>}
      </Link>

      {renderExpandableSection(
        FINANCES_PATH,
        "sidebar.finances",
        DollarSign,
        financesOpen,
        setFinancesOpen,
        financesActive,
        financesItems,
      )}

      <Link
        href={COMMERCIAL_PATH}
        prefetch
        onClick={() => setPendingHref(COMMERCIAL_PATH)}
        className={linkClass(COMMERCIAL_PATH, commercialActive)}
        title={collapsed ? t("sidebar.commercial") : undefined}
      >
        <BarChart3 className="h-5 w-5 shrink-0 text-quick-yellow" />
        {!collapsed && <span>{t("sidebar.commercial")}</span>}
      </Link>

      <Link
        href={BROKERAGE_PATH}
        prefetch
        onClick={() => setPendingHref(BROKERAGE_PATH)}
        className={linkClass(BROKERAGE_PATH, brokerageActive)}
        title={collapsed ? t("sidebar.brokerage") : undefined}
      >
        <Network className="h-5 w-5 shrink-0 text-quick-yellow" />
        {!collapsed && <span>{t("sidebar.brokerage")}</span>}
      </Link>

      <Link
        href={RATES_PATH}
        prefetch
        onClick={() => setPendingHref(RATES_PATH)}
        className={linkClass(RATES_PATH, ratesActive)}
        title={collapsed ? t("sidebar.rates") : undefined}
      >
        <Package className="h-5 w-5 shrink-0 text-quick-yellow" />
        {!collapsed && <span>{t("sidebar.rates")}</span>}
      </Link>

      {canManageUsers &&
        renderExpandableSection(
          "/platform/settings",
          "sidebar.settings",
          Settings,
          settingsOpen,
          setSettingsOpen,
          settingsActive,
          settingsItems,
        )}
    </nav>
  );

  return (
    <aside
      className={`flex h-full flex-col border-r border-white/5 bg-quick-gray-dark transition-all duration-200 ${
        collapsed ? "w-[68px]" : "w-60"
      }`}
    >
      <div className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-white/5 px-3 sm:h-16">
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
        <button
          type="button"
          onClick={onToggleCollapse}
          className="shrink-0 rounded-lg p-1.5 text-quick-gray-light transition hover:bg-white/5 hover:text-white"
          aria-label={collapsed ? t("sidebar.expand") : t("sidebar.collapse")}
          title={collapsed ? t("sidebar.expand") : t("sidebar.collapse")}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {isClient ? renderClientNav() : renderCompanyNav()}
      </div>
    </aside>
  );
}

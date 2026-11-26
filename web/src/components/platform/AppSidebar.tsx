"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bot,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Container,
  DollarSign,
  Home,
  LayoutDashboard,
  LineChart,
  Package,
  PackageOpen,
  Receipt,
  Settings,
  Truck,
  Users,
  Warehouse,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import BrandLogo from "@/components/BrandLogo";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";

type NavItem = {
  href: string;
  labelKey: string;
  icon: React.ComponentType<{ className?: string }>;
  disabled?: boolean;
  matchPrefix?: string;
};

const CUSTOMER_KPI_PATH = "/platform/customer-kpi";
const OPERATIONAL_OVERVIEW_PATH = "/platform/operational-overview";
const WAREHOUSE_PATH = "/platform/warehouse";
const FINANCES_PATH = "/platform/finances";
const COMMERCIAL_PATH = "/platform/commercial";
const BROKERAGE_PATH = "/platform/brokerage";
const RATES_PATH = "/platform/rates";
const SETTINGS_USERS_PATH = "/platform/settings/users";
const SETTINGS_ETL_STATUS_PATH = "/platform/settings/etl-status";

const customerKpiItems: NavItem[] = [
  { href: `${CUSTOMER_KPI_PATH}/inbound`, labelKey: "sidebar.inbound", icon: PackageOpen },
  { href: `${CUSTOMER_KPI_PATH}/outbound`, labelKey: "sidebar.outbound", icon: Truck },
  { href: `${CUSTOMER_KPI_PATH}/settings`, labelKey: "sidebar.customerKpiSettings", icon: Settings },
];

const financesItems: NavItem[] = [
  { href: `${FINANCES_PATH}/dashboard`, labelKey: "sidebar.financesDashboard", icon: LayoutDashboard },
  { href: `${FINANCES_PATH}/billing`, labelKey: "sidebar.financesBilling", icon: Receipt },
  { href: `${FINANCES_PATH}/settings`, labelKey: "sidebar.financesSettings", icon: Settings },
  { href: `${FINANCES_PATH}/settings/status-automations`, labelKey: "sidebar.statusAutomations", icon: Bot },
  { href: `${FINANCES_PATH}/settings/customers`, labelKey: "sidebar.financesCustomers", icon: Users },
];

const warehouseItems: NavItem[] = [
  { href: OPERATIONAL_OVERVIEW_PATH, labelKey: "sidebar.warehouseOverview", icon: ClipboardList },
  { href: `${WAREHOUSE_PATH}/receiving`, labelKey: "sidebar.warehouseReceiving", icon: PackageOpen, matchPrefix: `${WAREHOUSE_PATH}/receiving` },
  { href: `${WAREHOUSE_PATH}/storage`, labelKey: "sidebar.warehouseStorage", icon: Warehouse },
];

const settingsItems: NavItem[] = [
  { href: SETTINGS_USERS_PATH, labelKey: "sidebar.settingsUsers", icon: Users },
  { href: SETTINGS_ETL_STATUS_PATH, labelKey: "sidebar.settingsEtlStatus", icon: Activity },
];

const brokerageItems: NavItem[] = [
  { href: `${BROKERAGE_PATH}/dashboard`, labelKey: "sidebar.brokerageDashboard", icon: LayoutDashboard },
  { href: `${BROKERAGE_PATH}/quotes`, labelKey: "sidebar.brokerageQuotes", icon: ClipboardList },
  { href: `${BROKERAGE_PATH}/settings`, labelKey: "sidebar.brokerageSettings", icon: Settings },
];

type SidebarProps = {
  collapsed: boolean;
  onToggleCollapse: () => void;
};

export default function Sidebar({ collapsed, onToggleCollapse }: SidebarProps) {
  const pathname = usePathname();
  const { t } = useTranslation();
  const { user, canAccessPath } = useAuth();
  const isClient = user?.userType === "client";
  const fullAccess = Boolean(user?.features?.fullAccess || user?.profile?.name === "company_admin");

  const filterItems = useCallback(
    (items: NavItem[]) => {
      if (fullAccess) return items;
      // Exact href match so nested settings routes do not inherit a parent feature.
      return items.filter((item) => canAccessPath(item.href, { exact: true }));
    },
    [canAccessPath, fullAccess],
  );

  const visibleKpiItems = useMemo(() => filterItems(customerKpiItems), [filterItems]);
  const visibleFinancesItems = useMemo(() => filterItems(financesItems), [filterItems]);
  const visibleWarehouseItems = useMemo(() => filterItems(warehouseItems), [filterItems]);
  const visibleBrokerageItems = useMemo(() => filterItems(brokerageItems), [filterItems]);
  const visibleSettingsItems = useMemo(() => filterItems(settingsItems), [filterItems]);
  const showCommercial = fullAccess || canAccessPath(COMMERCIAL_PATH);
  const showRates = fullAccess || canAccessPath(RATES_PATH);

  const [pendingHref, setPendingHref] = useState<string | null>(null);
  const kpiActive = pendingHref?.startsWith(CUSTOMER_KPI_PATH) ?? pathname.startsWith(CUSTOMER_KPI_PATH);
  const warehouseActive = pendingHref
    ? pendingHref.startsWith(OPERATIONAL_OVERVIEW_PATH) || pendingHref.startsWith(WAREHOUSE_PATH)
    : pathname.startsWith(OPERATIONAL_OVERVIEW_PATH) || pathname.startsWith(WAREHOUSE_PATH);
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
  const [warehouseOpen, setWarehouseOpen] = useState(warehouseActive);
  const [brokerageOpen, setBrokerageOpen] = useState(brokerageActive);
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
    if (pathname.startsWith(OPERATIONAL_OVERVIEW_PATH) || pathname.startsWith(WAREHOUSE_PATH)) {
      setWarehouseOpen(true);
    }
  }, [pathname]);

  useEffect(() => {
    if (pathname.startsWith(BROKERAGE_PATH)) setBrokerageOpen(true);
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
  ) => {
    if (items.length === 0) return null;
    return (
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
              const itemActive = isActive(item.href) || (item.matchPrefix ? pathname.startsWith(item.matchPrefix) : false);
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
  };

  const renderClientNav = () => (
    <nav className="flex flex-col gap-2 p-3">
      {renderExpandableSection(
        CUSTOMER_KPI_PATH,
        "sidebar.customerKpi",
        LineChart,
        kpiOpen,
        setKpiOpen,
        kpiActive,
        visibleKpiItems,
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
        visibleKpiItems,
      )}

      {renderExpandableSection(
        FINANCES_PATH,
        "sidebar.finances",
        DollarSign,
        financesOpen,
        setFinancesOpen,
        financesActive,
        visibleFinancesItems,
      )}

      {showCommercial && (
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
      )}

      {renderExpandableSection(
        OPERATIONAL_OVERVIEW_PATH,
        "sidebar.operationalOverview",
        ClipboardList,
        warehouseOpen,
        setWarehouseOpen,
        warehouseActive,
        visibleWarehouseItems,
      )}

      {renderExpandableSection(
        BROKERAGE_PATH,
        "sidebar.brokerage",
        Container,
        brokerageOpen,
        setBrokerageOpen,
        brokerageActive,
        visibleBrokerageItems,
      )}

      {showRates && (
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
      )}

      {renderExpandableSection(
        "/platform/settings",
        "sidebar.settings",
        Settings,
        settingsOpen,
        setSettingsOpen,
        settingsActive,
        visibleSettingsItems,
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
        <div className="flex min-w-0 items-center">
          {!collapsed && <BrandLogo className="h-7 w-auto max-w-[148px]" />}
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

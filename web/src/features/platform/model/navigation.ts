export type NavGroup = "operate" | "analyze" | "configure";

export type NavLink = {
  id: string;
  href: string;
  labelKey: string;
  descriptionKey: string;
  group: NavGroup;
  matchPrefix?: string;
  /** When false, the link is skipped as the module landing unless it is the only accessible link. */
  landing?: boolean;
};

export type NavModule = {
  id: string;
  labelKey: string;
  descriptionKey: string;
  href: string;
  shortcut: string;
  gear?: boolean;
  links: NavLink[];
};

export const NAV_GROUPS: NavGroup[] = ["operate", "analyze", "configure"];

const kpi = "/platform/customer-kpi";
const finances = "/platform/finances";
const warehouse = "/platform/warehouse";
const brokerage = "/platform/brokerage";

export const PLATFORM_MODULES: NavModule[] = [
  {
    id: "home",
    labelKey: "sidebar.home",
    descriptionKey: "platformChrome.desc.home",
    href: "/platform",
    shortcut: "h",
    links: [],
  },
  {
    id: "transport",
    labelKey: "sidebar.brokerage",
    descriptionKey: "platformChrome.desc.transport",
    href: `${brokerage}/dashboard`,
    shortcut: "t",
    links: [
      { id: "transport-dashboard", href: `${brokerage}/dashboard`, labelKey: "sidebar.brokerageDashboard", descriptionKey: "platformChrome.item.brokerageDashboard", group: "operate" },
      { id: "transport-quotes", href: `${brokerage}/quotes`, labelKey: "sidebar.brokerageQuotes", descriptionKey: "platformChrome.item.brokerageQuotes", group: "operate" },
      { id: "transport-settings", href: `${brokerage}/settings`, labelKey: "sidebar.brokerageSettings", descriptionKey: "platformChrome.item.brokerageSettings", group: "configure" },
    ],
  },
  {
    id: "warehouse",
    labelKey: "sidebar.operationalOverview",
    descriptionKey: "platformChrome.desc.warehouse",
    href: "/platform/operational-overview",
    shortcut: "w",
    links: [
      { id: "warehouse-yms", href: `${warehouse}/yms`, labelKey: "sidebar.warehouseYms", descriptionKey: "platformChrome.item.warehouseYms", group: "operate", matchPrefix: `${warehouse}/yms`, landing: false },
      { id: "warehouse-overview", href: "/platform/operational-overview", labelKey: "sidebar.warehouseOverview", descriptionKey: "platformChrome.item.warehouseOverview", group: "operate" },
      { id: "warehouse-receiving", href: `${warehouse}/receiving`, labelKey: "sidebar.warehouseReceiving", descriptionKey: "platformChrome.item.warehouseReceiving", group: "operate", matchPrefix: `${warehouse}/receiving` },
      { id: "warehouse-storage", href: `${warehouse}/storage`, labelKey: "sidebar.warehouseStorage", descriptionKey: "platformChrome.item.warehouseStorage", group: "operate" },
      { id: "kpi-inbound", href: `${kpi}/inbound`, labelKey: "sidebar.inbound", descriptionKey: "platformChrome.item.inbound", group: "analyze" },
      { id: "kpi-outbound", href: `${kpi}/outbound`, labelKey: "sidebar.outbound", descriptionKey: "platformChrome.item.outbound", group: "analyze" },
      { id: "kpi-settings", href: `${kpi}/settings`, labelKey: "sidebar.customerKpiSettings", descriptionKey: "platformChrome.item.customerKpiSettings", group: "configure" },
    ],
  },
  {
    id: "commercial",
    labelKey: "sidebar.commercial",
    descriptionKey: "platformChrome.desc.commercial",
    href: "/platform/commercial",
    shortcut: "c",
    links: [],
  },
  {
    id: "finance",
    labelKey: "sidebar.finances",
    descriptionKey: "platformChrome.desc.finance",
    href: `${finances}/dashboard`,
    shortcut: "f",
    links: [
      { id: "finance-dashboard", href: `${finances}/dashboard`, labelKey: "sidebar.financesDashboard", descriptionKey: "platformChrome.item.financesDashboard", group: "operate" },
      { id: "finance-billing", href: `${finances}/billing`, labelKey: "sidebar.financesBilling", descriptionKey: "platformChrome.item.financesBilling", group: "operate" },
      { id: "finance-settings", href: `${finances}/settings`, labelKey: "sidebar.financesSettings", descriptionKey: "platformChrome.item.financesSettings", group: "configure" },
      { id: "finance-automations", href: `${finances}/settings/status-automations`, labelKey: "sidebar.statusAutomations", descriptionKey: "platformChrome.item.statusAutomations", group: "configure" },
      { id: "finance-customers", href: `${finances}/settings/customers`, labelKey: "sidebar.financesCustomers", descriptionKey: "platformChrome.item.financesCustomers", group: "configure" },
    ],
  },
  {
    id: "rates",
    labelKey: "sidebar.rates",
    descriptionKey: "platformChrome.desc.rates",
    href: "/platform/rates",
    shortcut: "r",
    links: [],
  },
  {
    id: "settings",
    labelKey: "sidebar.settings",
    descriptionKey: "platformChrome.desc.settings",
    href: "/platform/settings/users",
    shortcut: "s",
    gear: true,
    links: [
      { id: "settings-users", href: "/platform/settings/users", labelKey: "sidebar.settingsUsers", descriptionKey: "platformChrome.item.settingsUsers", group: "configure" },
      { id: "settings-etl", href: "/platform/settings/etl-status", labelKey: "sidebar.settingsEtlStatus", descriptionKey: "platformChrome.item.settingsEtlStatus", group: "configure" },
    ],
  },
];

export type AccessQuery = {
  isClient: boolean;
  fullAccess: boolean;
  canAccessPath: (href: string, options?: { exact?: boolean }) => boolean;
};

export function visibleModules(access: AccessQuery): NavModule[] {
  return PLATFORM_MODULES.flatMap((module) => {
    const next = filterModule(module, access);
    return next ? [next] : [];
  });
}

function filterModule(module: NavModule, access: AccessQuery): NavModule | null {
  if (access.isClient && module.id !== "warehouse") return null;
  if (module.links.length === 0) {
    if (module.id === "home") return module;
    return access.fullAccess || access.canAccessPath(module.href) ? module : null;
  }
  const links = access.fullAccess
    ? module.links
    : module.links.filter((link) => access.canAccessPath(link.href, { exact: true }));
  if (links.length === 0) return null;
  const href =
    access.fullAccess || access.canAccessPath(module.href)
      ? module.href
      : (links.find((link) => link.landing !== false)?.href ?? links[0].href);
  return { ...module, links, href };
}

export function activeModuleId(pathname: string): string | null {
  if (pathname === "/platform") return "home";
  if (pathname.startsWith("/platform/customer-kpi")) return "warehouse";
  if (pathname.startsWith("/platform/finances")) return "finance";
  if (pathname.startsWith("/platform/commercial")) return "commercial";
  if (pathname.startsWith("/platform/operational-overview") || pathname.startsWith("/platform/warehouse")) return "warehouse";
  if (pathname.startsWith("/platform/brokerage")) return "transport";
  if (pathname.startsWith("/platform/rates")) return "rates";
  if (pathname.startsWith("/platform/settings")) return "settings";
  return null;
}

export function linkIsActive(pathname: string, link: NavLink): boolean {
  if (link.matchPrefix) return pathname === link.href || pathname.startsWith(`${link.matchPrefix}/`) || pathname === link.matchPrefix;
  return pathname === link.href;
}

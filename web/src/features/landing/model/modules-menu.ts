export type PublicMenuGroup = "operate" | "analyze" | "engage";

export type PublicMenuIcon = "truck" | "warehouse" | "gauge" | "dollar" | "users" | "spark";

export type PublicMenuItem = {
  id: string;
  href: string;
  group: PublicMenuGroup;
  icon: PublicMenuIcon;
  nameKey: string;
  summaryKey: string;
};

export const PUBLIC_MENU_GROUPS: PublicMenuGroup[] = ["operate", "analyze", "engage"];

export const PUBLIC_MENU: PublicMenuItem[] = [
  {
    id: "transportation",
    href: "#red",
    group: "operate",
    icon: "truck",
    nameKey: "landing.chrome.menu.transportation.name",
    summaryKey: "landing.chrome.menu.transportation.summary",
  },
  {
    id: "warehouse",
    href: "#m-wh",
    group: "operate",
    icon: "warehouse",
    nameKey: "landing.chrome.menu.warehouse.name",
    summaryKey: "landing.chrome.menu.warehouse.summary",
  },
  {
    id: "customer-kpis",
    href: "#m-kpi",
    group: "analyze",
    icon: "gauge",
    nameKey: "landing.chrome.menu.customerKpis.name",
    summaryKey: "landing.chrome.menu.customerKpis.summary",
  },
  {
    id: "finance",
    href: "#m-fin",
    group: "analyze",
    icon: "dollar",
    nameKey: "landing.chrome.menu.finance.name",
    summaryKey: "landing.chrome.menu.finance.summary",
  },
  {
    id: "commercial",
    href: "#m-com",
    group: "engage",
    icon: "users",
    nameKey: "landing.chrome.menu.commercial.name",
    summaryKey: "landing.chrome.menu.commercial.summary",
  },
  {
    id: "agents",
    href: "#agentes",
    group: "engage",
    icon: "spark",
    nameKey: "landing.chrome.menu.agents.name",
    summaryKey: "landing.chrome.menu.agents.summary",
  },
];

export const PUBLIC_QUICK_LINKS = [
  { href: "#red", labelKey: "landing.chrome.quick.serviceMap", contextKey: "landing.chrome.menu.transportation.name" },
  { href: "#m-wh", labelKey: "landing.chrome.quick.warehouseMap", contextKey: "landing.chrome.menu.warehouse.name" },
  { href: "#m-com", labelKey: "landing.chrome.quick.dealTracking", contextKey: "landing.chrome.menu.commercial.name" },
] as const;

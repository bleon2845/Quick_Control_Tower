import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  Bot,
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

export const MODULE_ICONS: Record<string, LucideIcon> = {
  home: Home,
  transport: Container,
  warehouse: Warehouse,
  "customer-kpi": LineChart,
  commercial: BarChart3,
  finance: DollarSign,
  rates: Package,
  settings: Settings,
};

export const LINK_ICONS: Record<string, LucideIcon> = {
  "transport-dashboard": LayoutDashboard,
  "transport-quotes": ClipboardList,
  "transport-settings": Settings,
  "warehouse-overview": ClipboardList,
  "warehouse-receiving": PackageOpen,
  "warehouse-storage": Warehouse,
  "kpi-inbound": PackageOpen,
  "kpi-outbound": Truck,
  "kpi-settings": Settings,
  "finance-dashboard": LayoutDashboard,
  "finance-billing": Receipt,
  "finance-settings": Settings,
  "finance-automations": Bot,
  "finance-customers": Users,
  "settings-users": Users,
  "settings-etl": Activity,
};

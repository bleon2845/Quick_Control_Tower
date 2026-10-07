import {
  Container,
  Package,
  Plane,
  Ship,
  Truck,
  Warehouse,
  type LucideIcon,
} from "lucide-react";

export function blIcon(label: string): LucideIcon {
  const key = label.toUpperCase();
  if (key.includes("FTL") || key.includes("LTL")) return Truck;
  if (key.includes("WH") || key.includes("WAREHOUSE")) return Warehouse;
  if (key.includes("DRAY")) return Container;
  if (key.includes("AIR")) return Plane;
  if (key.includes("OCEAN") || key.includes("SEA")) return Ship;
  return Package;
}

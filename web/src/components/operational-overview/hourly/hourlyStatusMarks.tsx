import {
  FilePlus,
  Hourglass,
  Package,
  PackageCheck,
  PackageX,
  Play,
  Printer,
  ShieldAlert,
  Truck,
  type LucideIcon,
} from "lucide-react";

export const STATUS_MARK: Record<string, { Icon: LucideIcon; color: string }> = {
  FRAUDRISK: { Icon: ShieldAlert, color: "#1C1B19" },
  ONBACKORDER: { Icon: PackageX, color: "#1C1B19" },
  NEW: { Icon: FilePlus, color: "#1C1B19" },
  PRINTED: { Icon: Printer, color: "#1C1B19" },
  AWAITINGPICKING: { Icon: Hourglass, color: "#1C1B19" },
  PICKINGSTARTED: { Icon: Play, color: "#C9562A" },
  PICKED: { Icon: Package, color: "#C9562A" },
  PACKED: { Icon: PackageCheck, color: "#C9A227" },
  DESPATCHED: { Icon: Truck, color: "#1F6F4A" },
};

export function StatusGlyph({ status, className, color }: { status: string; className?: string; color?: string }) {
  const mark = STATUS_MARK[status] ?? { Icon: Package, color: "#1C1B19" };
  return <mark.Icon className={className} style={{ color: color ?? mark.color }} strokeWidth={2.25} aria-hidden />;
}

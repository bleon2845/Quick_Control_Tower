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
  FRAUDRISK: { Icon: ShieldAlert, color: "var(--t1)" },
  ONBACKORDER: { Icon: PackageX, color: "var(--t1)" },
  NEW: { Icon: FilePlus, color: "var(--t1)" },
  PRINTED: { Icon: Printer, color: "var(--t1)" },
  AWAITINGPICKING: { Icon: Hourglass, color: "var(--t1)" },
  PICKINGSTARTED: { Icon: Play, color: "var(--warn)" },
  PICKED: { Icon: Package, color: "var(--warn)" },
  PACKED: { Icon: PackageCheck, color: "var(--y-ink)" },
  DESPATCHED: { Icon: Truck, color: "var(--pos)" },
};

export function StatusGlyph({ status, className, color }: { status: string; className?: string; color?: string }) {
  const mark = STATUS_MARK[status] ?? { Icon: Package, color: "var(--t1)" };
  return <mark.Icon className={className} style={{ color: color ?? mark.color }} strokeWidth={2.25} aria-hidden />;
}

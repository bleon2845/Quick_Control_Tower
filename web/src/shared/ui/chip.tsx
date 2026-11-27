import type { ReactNode } from "react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type ChipProps = {
  label: string;
  selected?: boolean;
  icon?: ReactNode;
  onClick?: () => void;
};

export function Chip({ label, selected = false, icon, onClick }: ChipProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={`inline-flex h-9 items-center gap-1.5 rounded-full border px-3 text-[13px] font-medium ${cabinaFocus} ${
        selected ? "border-cabina-t1 bg-cabina-y text-cabina-on-y" : "border-cabina-b2 bg-cabina-s1 text-cabina-t1"
      }`}
    >
      {icon}
      {label}
    </button>
  );
}

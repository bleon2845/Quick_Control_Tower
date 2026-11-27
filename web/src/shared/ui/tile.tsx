import type { ReactNode } from "react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type TileProps = {
  label: string;
  selected?: boolean;
  icon: ReactNode;
  onClick?: () => void;
};

export function Tile({ label, selected = false, icon, onClick }: TileProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={`flex h-[84px] w-[92px] flex-col items-center justify-center gap-1.5 rounded-xl border text-[12.5px] font-semibold ${cabinaFocus} ${
        selected
          ? "border-cabina-t1 bg-cabina-y text-cabina-on-y"
          : "border-cabina-b1 bg-cabina-s1 text-cabina-t1 hover:-translate-y-0.5 hover:border-cabina-y"
      }`}
    >
      {icon}
      {label}
    </button>
  );
}

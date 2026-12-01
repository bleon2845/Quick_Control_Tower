import { cabinaFocus } from "@/shared/ui/kpi-card";

type TabItem = {
  id: string;
  label: string;
};

type TabsProps = {
  label: string;
  value: string;
  items: TabItem[];
  onChange: (id: string) => void;
};

export function Tabs({ label, value, items, onChange }: TabsProps) {
  return (
    <div className="flex gap-[22px] border-b border-cabina-b1" role="tablist" aria-label={label}>
      {items.map((item) => {
        const active = item.id === value;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(item.id)}
            className={`h-[38px] border-b-2 text-[13px] font-medium ${cabinaFocus} ${
              active ? "border-cabina-y text-cabina-t1" : "border-transparent text-cabina-t2"
            }`}
          >
            {item.label}
          </button>
        );
      })}
    </div>
  );
}

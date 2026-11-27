import { cabinaFocus } from "@/shared/ui/kpi-card";

type SegmentedOption = {
  id: string;
  label: string;
};

type SegmentedControlProps = {
  label: string;
  value: string;
  options: SegmentedOption[];
  disabledIds?: string[];
  onChange: (id: string) => void;
};

export function SegmentedControl({ label, value, options, disabledIds = [], onChange }: SegmentedControlProps) {
  return (
    <div className="inline-flex rounded-[9px] border border-cabina-b1 bg-cabina-s3 p-[3px]" role="group" aria-label={label}>
      {options.map((option) => {
        const active = option.id === value;
        const disabled = disabledIds.includes(option.id);
        return (
          <button
            key={option.id}
            type="button"
            aria-pressed={active}
            disabled={disabled}
            onClick={() => onChange(option.id)}
            className={`h-[26px] rounded-md px-3 text-[12.5px] font-medium disabled:cursor-not-allowed disabled:text-cabina-t3 ${cabinaFocus} ${
              active ? "bg-cabina-s1 text-cabina-t1 shadow-card" : "text-cabina-t2"
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

type CabinaSelectProps = {
  id?: string;
  value: string;
  onChange: (value: string) => void;
  options: Array<{ value: string; label: string }>;
  ariaLabel: string;
  className?: string;
};

export function CabinaSelect({ id, value, onChange, options, ariaLabel, className = "" }: CabinaSelectProps) {
  return (
    <select
      id={id}
      aria-label={ariaLabel}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={`h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${className}`}
    >
      {options.map((option) => (
        <option key={option.value || option.label} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  );
}

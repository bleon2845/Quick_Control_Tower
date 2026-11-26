const TONE = {
  pos: "cabina-tone-pos",
  neg: "cabina-tone-neg",
  warn: "cabina-tone-warn",
  info: "cabina-tone-info",
  y: "cabina-tone-y",
  n: "cabina-tone-n",
} as const;

export type BadgeTone = keyof typeof TONE;

export function StatusBadge({ label, tone }: { label: string; tone: BadgeTone }) {
  return (
    <span className={`inline-flex h-[22px] items-center gap-1.5 rounded-md border px-2 text-[12px] font-medium ${TONE[tone]}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {label}
    </span>
  );
}

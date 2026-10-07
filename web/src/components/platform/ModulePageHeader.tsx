import type { ReactNode } from "react";

type ModulePageHeaderProps = {
  kicker: ReactNode;
  title: ReactNode;
  subtitle?: ReactNode;
  aside?: ReactNode;
};

export default function ModulePageHeader({ kicker, title, subtitle, aside }: ModulePageHeaderProps) {
  return (
    <div className="mb-8 border-b border-ledger-rule pb-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="mb-2 text-[11px] font-medium uppercase tracking-[0.18em] text-ledger-ink-3">
            {kicker}
          </p>
          <h1 className="font-serif text-[30px] font-normal leading-tight text-ledger-ink">{title}</h1>
          {subtitle ? <p className="mt-2 max-w-3xl text-[13px] text-ledger-ink-2">{subtitle}</p> : null}
        </div>
        {aside}
      </div>
    </div>
  );
}

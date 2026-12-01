import type { ReactNode } from "react";

type PageHeaderProps = {
  title: string;
  subtitle?: string;
  dataAsOfLabel?: string;
  dataAsOf?: string;
  actions?: ReactNode;
};

export function PageHeader({ title, subtitle, dataAsOfLabel, dataAsOf, actions }: PageHeaderProps) {
  return (
    <header className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-[22px] font-semibold leading-tight tracking-[-0.02em] text-cabina-t1">{title}</h1>
        {subtitle ? <p className="mt-1 text-[13px] text-cabina-t2">{subtitle}</p> : null}
        {dataAsOf && dataAsOfLabel ? (
          <p className="mt-1 flex items-center gap-2 text-[12px] text-cabina-t2">
            <span className="h-[7px] w-[7px] rounded-full bg-cabina-pos" aria-hidden />
            {dataAsOfLabel} {dataAsOf}
          </p>
        ) : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

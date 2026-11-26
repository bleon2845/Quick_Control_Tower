import type { ReactNode } from "react";

type PanelCardProps = {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
};

export function PanelCard({ title, aside, children }: PanelCardProps) {
  return (
    <section className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <header className="flex h-12 items-center justify-between gap-3 border-b border-cabina-b1 px-4">
        <h3 className="text-[13.5px] font-semibold text-cabina-t1">{title}</h3>
        {aside ? <div className="flex items-center gap-3 text-[11.5px] text-cabina-t3">{aside}</div> : null}
      </header>
      <div className="min-h-0 flex-1">{children}</div>
    </section>
  );
}

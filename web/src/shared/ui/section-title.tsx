import type { ReactNode } from "react";
import Link from "next/link";
import { ChevronRight } from "lucide-react";

type SectionTitleProps = {
  title: string;
  count?: string;
  badge?: string;
  href?: string;
  linkLabel?: string;
  actions?: ReactNode;
};

export function SectionTitle({ title, count, badge, href, linkLabel, actions }: SectionTitleProps) {
  return (
    <div className="mb-2.5 flex h-[30px] items-center gap-2">
      <span className="h-[18px] w-1 shrink-0 rounded-sm bg-cabina-y" aria-hidden />
      <h2 className="shrink-0 text-[17px] font-semibold tracking-[-0.015em] text-cabina-t1">{title}</h2>
      {count ? (
        <span className="rounded-[5px] bg-cabina-s3 px-1.5 py-px font-mono text-[11px] text-cabina-t2">{count}</span>
      ) : null}
      {badge ? (
        <span className="cabina-tone-neg rounded-md border px-2 py-0.5 text-[12px] font-medium">
          {badge}
        </span>
      ) : null}
      <span className="h-px min-w-4 flex-1 bg-cabina-b2" aria-hidden />
      {actions}
      {href && linkLabel ? (
        <Link
          href={href}
          className="inline-flex items-center gap-0.5 text-[12.5px] text-cabina-t2 hover:text-cabina-t1 focus:outline-none focus-visible:ring-2 focus-visible:ring-cabina-y focus-visible:ring-offset-2"
        >
          {linkLabel}
          <ChevronRight className="h-3.5 w-3.5" aria-hidden />
        </Link>
      ) : null}
    </div>
  );
}

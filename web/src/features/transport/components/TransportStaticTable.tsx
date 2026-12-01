"use client";

import { memo, useMemo, useState } from "react";
import TableCsvExportButton from "@/shared/ui/table-csv-export-button";
import TransportGrid from "@/features/transport/components/TransportGrid";
import type { TransportVariationStatus } from "@/types/brokerage";

type TransportStaticTableProps = {
  title: string;
  rows: Record<string, unknown>[];
  growthStatus?: Array<Record<string, TransportVariationStatus | null>>;
  downloadFilename: string;
  emptyLabel?: string;
};

function TransportStaticTableInner({ title, rows, growthStatus, downloadFilename, emptyLabel = "No data available." }: TransportStaticTableProps) {
  const [open, setOpen] = useState(true);
  const columns = useMemo(() => (rows[0] ? Object.keys(rows[0]) : []), [rows]);
  if (!rows.length) return null;

  return (
    <section className="mb-4 overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-4 py-3">
        <h3 className="text-[13.5px] font-semibold text-cabina-t1">{title}</h3>
        <div className="flex items-center gap-2">
          <TableCsvExportButton
            rows={rows}
            columns={columns}
            totalRows={rows.length}
            downloadFilename={downloadFilename}
            className="inline-flex h-8 items-center rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[12px] font-medium text-cabina-t1"
          />
          <button type="button" onClick={() => setOpen((value) => !value)} className="h-8 rounded-lg border border-cabina-b2 px-3 text-[12px] font-medium text-cabina-t1">
            {open ? "Hide" : "Show"}
          </button>
        </div>
      </div>
      {open ? <TransportGrid rows={rows} columns={columns} growthStatus={growthStatus} emptyLabel={emptyLabel} /> : null}
    </section>
  );
}

export default memo(TransportStaticTableInner);

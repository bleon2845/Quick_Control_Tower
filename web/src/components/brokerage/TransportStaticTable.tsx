"use client";

import { memo, useMemo, useState } from "react";
import FinanceTablePanel from "@/components/finance/FinanceTablePanel";
import FinanceGrid from "@/components/finance/FinanceGrid";

type TransportStaticTableProps = {
  title: string;
  rows: Record<string, unknown>[];
  downloadFilename: string;
  emptyLabel?: string;
  /** Always visible (Commercial YTD pattern). Default true. */
  fixed?: boolean;
};

/**
 * Client-side AG Grid table matching Finances / tables-ui.md
 * (FinanceTablePanel + FinanceGrid). Data already formatted as display strings.
 */
function TransportStaticTableInner({
  title,
  rows,
  downloadFilename,
  emptyLabel = "No data available.",
  fixed = true,
}: TransportStaticTableProps) {
  const [open, setOpen] = useState(fixed);
  const columns = useMemo(() => (rows[0] ? Object.keys(rows[0]) : []), [rows]);

  if (!rows.length) {
    return null;
  }

  return (
    <FinanceTablePanel
      title={title}
      totalRows={rows.length}
      rows={rows}
      columns={columns}
      downloadFilename={downloadFilename}
      open={open}
      onToggle={() => setOpen((v) => !v)}
      fixed={fixed}
    >
      <FinanceGrid rows={rows} columns={columns} emptyLabel={emptyLabel} />
    </FinanceTablePanel>
  );
}

export default memo(TransportStaticTableInner);

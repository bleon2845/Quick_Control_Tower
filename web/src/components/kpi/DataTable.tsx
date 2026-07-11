"use client";

import { memo, useMemo, useRef, useState } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";

type DataTableProps = {
  title: string;
  rows: Record<string, unknown>[];
  totalRows?: number;
  downloadFilename?: string;
  fetchAllRowsForExport?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
  normalizeFinance?: boolean;
  maxHeight?: number;
  virtualize?: boolean;
};

const ROW_HEIGHT = 34;
const VIRTUALIZE_THRESHOLD = 40;

function DataTableInner({
  title,
  rows,
  totalRows,
  downloadFilename,
  fetchAllRowsForExport,
  normalizeFinance = false,
  maxHeight = 400,
  virtualize = true,
}: DataTableProps) {
  const [search, setSearch] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const columns = useMemo(() => (rows[0] ? Object.keys(rows[0]) : []), [rows]);

  const filtered = useMemo(() => {
    if (!search.trim()) return rows;
    const q = search.toLowerCase();
    return rows.filter((row) =>
      columns.some((col) => String(row[col] ?? "").toLowerCase().includes(q)),
    );
  }, [rows, columns, search]);

  const useVirtual = virtualize && filtered.length >= VIRTUALIZE_THRESHOLD;

  const virtualizer = useVirtualizer({
    count: useVirtual ? filtered.length : 0,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => ROW_HEIGHT,
    overscan: 12,
  });

  if (!rows.length) {
    return (
      <div className="glass-card p-6">
        <h3 className="mb-2 font-semibold text-white">{title}</h3>
        <p className="text-sm text-quick-gray-light">No data available for the selected filters.</p>
      </div>
    );
  }

  const virtualRows = virtualizer.getVirtualItems();
  const paddingTop = useVirtual && virtualRows.length > 0 ? virtualRows[0].start : 0;
  const paddingBottom =
    useVirtual && virtualRows.length > 0
      ? virtualizer.getTotalSize() - (virtualRows.at(-1)?.end ?? 0)
      : 0;

  return (
    <div className="glass-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/5 p-4">
        <div>
          <h3 className="font-semibold text-white">{title}</h3>
          {totalRows != null && (
            <p className="text-xs text-quick-gray-light">
              Showing {Math.min(rows.length, filtered.length)} of {totalRows} rows
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <input
            type="search"
            placeholder="Search…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="rounded-lg border border-white/10 bg-quick-black/60 px-3 py-1.5 text-sm text-white"
          />
          <TableCsvExportButton
            rows={rows}
            columns={columns}
            totalRows={totalRows}
            downloadFilename={downloadFilename}
            fetchAllRows={fetchAllRowsForExport}
            normalizeFinance={normalizeFinance}
          />
        </div>
      </div>
      <div ref={scrollRef} className="overflow-auto" style={{ maxHeight }}>
        <table className="min-w-full text-left text-xs">
          <thead className="sticky top-0 z-10 bg-quick-gray-dark">
            <tr>
              {columns.map((col) => (
                <th key={col} className="whitespace-nowrap px-3 py-2 font-semibold text-quick-yellow">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {useVirtual ? (
              <>
                {paddingTop > 0 && (
                  <tr aria-hidden>
                    <td colSpan={columns.length} style={{ height: paddingTop, padding: 0, border: 0 }} />
                  </tr>
                )}
                {virtualRows.map((virtualRow) => {
                  const row = filtered[virtualRow.index];
                  return (
                    <tr key={virtualRow.key} className="border-t border-white/5 hover:bg-white/5">
                      {columns.map((col) => (
                        <td key={col} className="whitespace-nowrap px-3 py-2 text-quick-gray-light">
                          {String(row[col] ?? "")}
                        </td>
                      ))}
                    </tr>
                  );
                })}
                {paddingBottom > 0 && (
                  <tr aria-hidden>
                    <td colSpan={columns.length} style={{ height: paddingBottom, padding: 0, border: 0 }} />
                  </tr>
                )}
              </>
            ) : (
              filtered.map((row, i) => (
                <tr key={i} className="border-t border-white/5 hover:bg-white/5">
                  {columns.map((col) => (
                    <td key={col} className="whitespace-nowrap px-3 py-2 text-quick-gray-light">
                      {String(row[col] ?? "")}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default memo(DataTableInner);

"use client";

import { memo, useMemo } from "react";
import DataTable from "@/components/kpi/DataTable";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";

type FinanceDataTableProps = {
  title: string;
  rows: Record<string, unknown>[];
  totalRows?: number;
  downloadFilename?: string;
  fetchAllRowsForExport?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
};

function isTotalRow(row: Record<string, unknown>, columns: string[]): boolean {
  const first = String(row[columns[0]] ?? "").trim().toUpperCase();
  if (first === "TOTAL") return true;
  return columns.some((col) => String(row[col] ?? "").trim().toUpperCase() === "TOTAL");
}

function isGrowthColumn(column: string): boolean {
  const lower = column.toLowerCase();
  return lower.includes("growth") || lower.includes("crec") || column.includes("%");
}

function growthCellClass(value: unknown): string {
  const text = String(value ?? "").trim();
  if (!text || text === "—") return "";
  const num = parseFloat(text.replace(/[^0-9.-]/g, ""));
  if (Number.isNaN(num)) return "";
  if (num < 0) return "text-[#ff5c5c] font-bold";
  if (num > 0) return "text-[#4ade80] font-bold";
  return "text-quick-yellow font-bold";
}

function isLabelColumn(column: string, columns: string[]): boolean {
  const first = columns[0];
  return column === first || column.toLowerCase() === "bdm" || column.toLowerCase() === "bl";
}

function FinanceDataTableInner({
  title,
  rows,
  totalRows,
  downloadFilename,
  fetchAllRowsForExport,
}: FinanceDataTableProps) {
  const columns = useMemo(() => (rows[0] ? Object.keys(rows[0]) : []), [rows]);

  if (!rows.length) {
    return (
      <DataTable
        title={title}
        rows={rows}
        totalRows={totalRows}
        downloadFilename={downloadFilename}
        fetchAllRowsForExport={fetchAllRowsForExport}
        virtualize={false}
        maxHeight={480}
      />
    );
  }

  return (
    <div className="overflow-x-auto bg-[#111111]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/5 px-4 py-3">
        <div>
          <h3 className="font-semibold text-white">{title}</h3>
          {totalRows != null && (
            <p className="text-xs text-quick-gray-light">{totalRows.toLocaleString()} rows</p>
          )}
        </div>
        <TableCsvExportButton
          rows={rows}
          columns={columns}
          totalRows={totalRows}
          downloadFilename={downloadFilename}
          fetchAllRows={fetchAllRowsForExport}
        />
      </div>
      <table className="w-full min-w-[640px] border-collapse text-sm">
        <thead>
          <tr>
            {columns.map((col) => (
              <th
                key={col}
                className={`border border-quick-black bg-quick-yellow px-3 py-2.5 text-[11px] font-bold uppercase tracking-wide text-quick-black whitespace-nowrap ${
                  isLabelColumn(col, columns) ? "text-left" : "text-right"
                }`}
              >
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => {
            const isTotal = isTotalRow(row, columns);
            return (
              <tr key={idx} className="group">
                {columns.map((col) => {
                  const raw = row[col];
                  const display = raw == null ? "—" : String(raw);
                  const align = isLabelColumn(col, columns)
                    ? "text-left font-semibold"
                    : "text-right tabular-nums";
                  const totalStyle = isTotal
                    ? "bg-quick-yellow text-quick-black font-bold border-quick-black"
                    : "bg-[#1A1A1A] text-[#F5F5F5] border-white/10 group-hover:bg-quick-yellow/10";
                  const growthStyle =
                    !isTotal && isGrowthColumn(col) ? growthCellClass(raw) : "";
                  return (
                    <td
                      key={col}
                      className={`border px-3 py-2 ${align} ${totalStyle} ${growthStyle}`}
                    >
                      {display}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default memo(FinanceDataTableInner);

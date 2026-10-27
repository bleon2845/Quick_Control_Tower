"use client";

import { memo, useMemo } from "react";
import DataTable from "@/components/kpi/DataTable";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import {
  growthCellTone,
  isGrowthColumn,
  isLabelColumn,
  resolveFinanceTableColumns,
  toneClassName,
} from "@/lib/financeTableFormat";

type FinanceDataTableProps = {
  title: string;
  rows: Record<string, unknown>[];
  columns?: string[];
  totalRows?: number;
  downloadFilename?: string;
  fetchAllRowsForExport?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
  normalizeFinance?: boolean;
};

function isTotalRow(row: Record<string, unknown>, columns: string[]): boolean {
  const first = String(row[columns[0]] ?? "").trim().toUpperCase();
  if (first === "TOTAL") return true;
  return columns.some((col) => String(row[col] ?? "").trim().toUpperCase() === "TOTAL");
}

function FinanceDataTableInner({
  title,
  rows,
  columns: columnsProp,
  totalRows,
  downloadFilename,
  fetchAllRowsForExport,
  normalizeFinance = false,
}: FinanceDataTableProps) {
  const columns = useMemo(
    () => resolveFinanceTableColumns(rows, columnsProp),
    [columnsProp, rows],
  );

  if (!rows.length) {
    return (
      <DataTable
        title={title}
        rows={rows}
        totalRows={totalRows}
        downloadFilename={downloadFilename}
        fetchAllRowsForExport={fetchAllRowsForExport}
        normalizeFinance={normalizeFinance}
        virtualize={false}
        maxHeight={480}
      />
    );
  }

  return (
    <div className="fin-table-wrap rounded-lg border border-white/5 shadow-lg shadow-black/20">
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
          normalizeFinance={normalizeFinance}
        />
      </div>
      <table className="fin-table min-w-[640px]">
        <thead>
          <tr>
            {columns.map((col) => (
              <th
                key={col}
                className={isLabelColumn(col, columns) ? "fin-left" : "fin-right"}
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
              <tr key={idx} className={isTotal ? "fin-total-row" : undefined}>
                {columns.map((col) => {
                  const raw = row[col];
                  const display = raw == null ? "—" : String(raw);
                  const tone = !isTotal && isGrowthColumn(col) ? growthCellTone(raw) : null;
                  return (
                    <td
                      key={col}
                      className={`${isLabelColumn(col, columns) ? "fin-left" : "fin-right"} ${toneClassName(tone)}`}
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

"use client";

import { complianceTone, tableGrowthTone } from "@/features/finance/model/format";
import { isGrowthColumn, isLabelColumn } from "@/lib/financeTableFormat";
import type { FinanceComplianceStatus, FinanceGrowthStatus } from "@/types/finance";
import type { BadgeTone } from "@/shared/ui/status-badge";

type FinanceRowsTableProps = {
  columns: string[];
  rows: Array<Record<string, unknown>>;
  growthStatus?: Array<Record<string, FinanceGrowthStatus | null>>;
  complianceStatus?: Array<Record<string, FinanceComplianceStatus | null>>;
};

const CELL: Record<BadgeTone, string> = {
  pos: "bg-series-pos-bg text-series-pos",
  neg: "bg-error-wash text-error-ink",
  y: "bg-series-mid-bg text-series-mid",
  warn: "bg-cabina-warn/10 text-cabina-warn",
  info: "bg-cabina-info/10 text-cabina-info",
  n: "bg-cabina-s3 text-cabina-t2",
};

function cellTone(
  column: string,
  isTotal: boolean,
  growthStatus: string | null | undefined,
  complianceStatus: string | null | undefined,
): BadgeTone | null {
  if (isTotal) return null;
  if (isGrowthColumn(column)) return tableGrowthTone(growthStatus);
  return complianceTone(complianceStatus);
}

function isTotal(row: Record<string, unknown>, columns: string[]): boolean {
  if (String(row.BL ?? "").trim().toUpperCase() === "TOTAL") return true;
  const first = String(row[columns[0]] ?? "").trim().toUpperCase();
  if (first === "TOTAL") return true;
  return columns.some((column) => String(row[column] ?? "").trim().toUpperCase() === "TOTAL");
}

export function FinanceRowsTable({ columns, rows, growthStatus, complianceStatus }: FinanceRowsTableProps) {
  return (
    <div className="max-h-[360px] overflow-auto">
      <table className="finance-cabina-table w-max min-w-full border-collapse text-[13px]">
        <thead className="sticky top-0 z-[1]">
          <tr className="border-b-2 border-th-accent bg-th-bg text-left text-[12px] font-semibold text-th-tx">
            {columns.map((column) => (
              <th key={column} className={`h-9 whitespace-nowrap px-3 ${isLabelColumn(column, columns) ? "" : "text-right"}`}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => {
            const total = isTotal(row, columns);
            return (
              <tr
                key={`${String(row.BL ?? row[columns[0]] ?? index)}-${index}`}
                className={`border-b border-cabina-b1 last:border-0 ${total ? "border-t border-t-cabina-t1 bg-cabina-s2 font-semibold" : "hover:bg-cabina-s2"}`}
              >
                {columns.map((column) => {
                  const raw = row[column];
                  const display = raw == null || raw === "" ? "—" : String(raw);
                  const tone = cellTone(
                    column,
                    total,
                    growthStatus?.[index]?.[column],
                    complianceStatus?.[index]?.[column],
                  );
                  const numeric = !isLabelColumn(column, columns);
                  return (
                    <td
                      key={column}
                      className={`h-11 whitespace-nowrap px-3 ${tone ? CELL[tone] : "text-cabina-t1"} ${
                        numeric ? "text-right font-semibold tabular-nums" : ""
                      }`}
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

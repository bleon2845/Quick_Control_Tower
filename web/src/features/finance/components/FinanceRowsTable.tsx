"use client";

import { complianceTone, tableGrowthTone } from "@/features/finance/model/format";
import {
  isComplianceColumn,
  isGrowthColumn,
  isLabelColumn,
  parseDisplayPct,
} from "@/lib/financeTableFormat";
import type { FinanceComplianceStatus, FinanceGrowthStatus } from "@/types/finance";
import type { BadgeTone } from "@/shared/ui/status-badge";

type FinanceRowsTableProps = {
  columns: string[];
  rows: Array<Record<string, unknown>>;
  growthStatus?: Array<Record<string, FinanceGrowthStatus | null>>;
  complianceStatus?: Array<Record<string, FinanceComplianceStatus | null>>;
};

const CELL: Record<BadgeTone, string> = {
  pos: "fin-cell-pos",
  neg: "fin-cell-neg",
  y: "fin-cell-mid",
  warn: "fin-cell-mid",
  info: "bg-cabina-info/10 text-cabina-info",
  n: "fin-cell-neutral",
};

function growthStatusFromPct(pct: number | null): string | null {
  if (pct == null) return null;
  if (pct > 0) return "positive";
  if (pct < 0) return "negative";
  return "neutral";
}

function cellTone(
  column: string,
  isTotal: boolean,
  raw: unknown,
  growthStatus: string | null | undefined,
  complianceStatus: string | null | undefined,
): BadgeTone | null {
  if (isTotal) return null;
  if (isGrowthColumn(column)) {
    return tableGrowthTone(growthStatus) ?? tableGrowthTone(growthStatusFromPct(parseDisplayPct(raw)));
  }
  if (!isComplianceColumn(column)) return null;
  return complianceTone(complianceStatus) ?? fallbackComplianceTone(raw);
}

function fallbackComplianceTone(raw: unknown): BadgeTone | null {
  const pct = parseDisplayPct(raw);
  if (pct == null) return null;
  if (pct >= 100) return "pos";
  if (pct >= 90) return "y";
  return "neg";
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
                    raw,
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

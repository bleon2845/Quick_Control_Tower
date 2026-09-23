"use client";

import {
  complianceCellTone,
  isLabelColumn,
  toneClassName,
} from "@/lib/financeTableFormat";

type FinanceComplianceTableProps = {
  columns: string[];
  rows: Record<string, string>[];
};

export default function FinanceComplianceTable({ columns, rows }: FinanceComplianceTableProps) {
  if (!rows.length) return null;

  return (
    <div className="fin-table-wrap mb-6 rounded-lg border border-white/5 shadow-lg shadow-black/20">
      <table className="fin-table fin-table-compliance">
        <colgroup>
          {columns.map((col) => (
            <col key={col} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col} title={col}>
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => {
            const isTotal = row.BL === "TOTAL";
            return (
              <tr key={`${row.BL}-${idx}`} className={isTotal ? "fin-total-row" : undefined}>
                {columns.map((col) => {
                  const cellValue = row[col] ?? "—";
                  const tone = !isTotal ? complianceCellTone(cellValue, col) : null;
                  return (
                    <td
                      key={col}
                      className={`${isLabelColumn(col) ? "fin-left" : "fin-right"} ${toneClassName(tone)}`}
                    >
                      {cellValue}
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

"use client";

type FinanceComplianceTableProps = {
  columns: string[];
  rows: Record<string, string>[];
};

function parseCompliancePct(value: string): number | null {
  const num = parseFloat(value.replace(/[^0-9.-]/g, ""));
  return Number.isNaN(num) ? null : num;
}

function isComplianceColumn(column: string): boolean {
  const lower = column.toLowerCase();
  return lower.includes("compliance") || lower.includes("compl.") || column.includes("%");
}

function complianceCellClass(value: string, column: string): string {
  if (!isComplianceColumn(column)) return "";
  const pct = parseCompliancePct(value);
  if (pct == null) return "";
  if (pct < 90) return "text-[#ff5c5c] font-bold";
  if (pct < 98) return "text-quick-yellow font-bold";
  return "text-[#4ade80] font-bold";
}

function isLabelColumn(column: string): boolean {
  return column === "BL";
}

export default function FinanceComplianceTable({ columns, rows }: FinanceComplianceTableProps) {
  if (!rows.length) return null;

  return (
    <div className="mb-6 overflow-x-auto bg-[#111111]">
      <table className="w-full min-w-[720px] border-collapse text-sm sm:text-base">
        <thead>
          <tr>
            {columns.map((col) => (
              <th
                key={col}
                className={`border border-quick-black bg-quick-yellow px-3 py-3 text-xs font-bold uppercase tracking-wide text-quick-black whitespace-nowrap sm:text-sm ${
                  isLabelColumn(col) ? "text-left" : "text-right"
                }`}
              >
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => {
            const isTotal = row.BL === "TOTAL";
            return (
              <tr key={`${row.BL}-${idx}`} className="group">
                {columns.map((col) => {
                  const cellValue = row[col] ?? "—";
                  const align = isLabelColumn(col) ? "text-left font-bold" : "text-right tabular-nums";
                  const totalStyle = isTotal
                    ? "bg-quick-yellow text-quick-black font-bold border-quick-black"
                    : "bg-[#1A1A1A] text-[#F5F5F5] border-white/10 group-hover:bg-quick-yellow/10";
                  return (
                    <td
                      key={col}
                      className={`border px-3 py-2.5 ${align} ${totalStyle} ${!isTotal ? complianceCellClass(cellValue, col) : ""}`}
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

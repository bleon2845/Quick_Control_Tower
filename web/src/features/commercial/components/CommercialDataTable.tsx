"use client";

import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { useTranslation } from "@/i18n/LanguageProvider";

const HEAT = ["#ECE8DF", "#DDD8CC", "#A9A498", "#5C5850", "#1C1B19"] as const;

type Props = {
  title: string;
  rows: Record<string, unknown>[];
  totalRows: number;
  heatmap?: boolean;
  downloadFilename?: string;
  fetchAllRowsForExport?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
};

function heatStyle(value: number, max: number): { backgroundColor: string; color: string } {
  if (max <= 0 || value <= 0) {
    return { backgroundColor: "#FAF8F4", color: "#5C5850" };
  }
  const intensity = Math.min(1, value / max);
  const index = Math.min(HEAT.length - 1, Math.round(intensity * (HEAT.length - 1)));
  return {
    backgroundColor: HEAT[index],
    color: index >= 3 ? "#FFFFFF" : "#1C1B19",
  };
}

export default function CommercialDataTable({
  title,
  rows,
  totalRows,
  heatmap,
  downloadFilename,
  fetchAllRowsForExport,
}: Props) {
  const { t } = useTranslation();

  if (!rows.length) return null;

  const columns = Object.keys(rows[0]);
  let maxVal = 0;
  if (heatmap) {
    for (const row of rows) {
      for (const col of columns) {
        if (col === "Comercial") continue;
        const n = Number(row[col]);
        if (!Number.isNaN(n)) maxVal = Math.max(maxVal, n);
      }
    }
  }

  return (
    <div className="overflow-x-auto">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-quick-gray-light">
          {totalRows.toLocaleString()} {t("commercial.tableRows")}
        </p>
        <TableCsvExportButton
          rows={rows}
          columns={columns}
          totalRows={totalRows}
          downloadFilename={downloadFilename}
          fetchAllRows={fetchAllRowsForExport}
        />
      </div>
      <table className="finance-cabina-table w-max min-w-full border-collapse text-[13px]">
        <thead className="sticky top-0 z-[1]">
          <tr className="border-b-2 border-th-accent bg-th-bg text-left text-[12px] font-semibold text-th-tx">
            {columns.map((col) => (
              <th
                key={col}
                className="h-9 whitespace-nowrap px-3"
              >
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((col) => {
                const raw = row[col];
                const num = Number(raw);
                const isNum = heatmap && col !== "Comercial" && !Number.isNaN(num);
                return (
                  <td
                    key={col}
                    className="border border-ledger-rule-soft px-3 py-2 text-center text-[0.75rem] font-normal"
                    style={
                      isNum
                        ? heatStyle(num, maxVal)
                        : undefined
                    }
                  >
                    {String(raw ?? "")}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

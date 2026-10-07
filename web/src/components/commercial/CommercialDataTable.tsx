"use client";

import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { LEDGER_COLORS } from "@/components/kpi/charts/theme";
import { useTranslation } from "@/i18n/LanguageProvider";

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
    return { backgroundColor: LEDGER_COLORS.paper, color: LEDGER_COLORS.ink2 };
  }
  const intensity = Math.min(1, value / max);
  const stops = LEDGER_COLORS.map;
  const index = Math.min(stops.length - 1, Math.round(intensity * (stops.length - 1)));
  return {
    backgroundColor: stops[index],
    color: index >= 3 ? LEDGER_COLORS.labelOnDark : LEDGER_COLORS.ink,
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
      <table className="w-full min-w-[640px] border-collapse text-sm">
        <thead>
          <tr>
            {columns.map((col) => (
              <th
                key={col}
                className="border border-quick-yellow/20 bg-quick-yellow px-3 py-2 text-left text-[10px] font-bold uppercase tracking-wide text-quick-black"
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
                        : { backgroundColor: LEDGER_COLORS.surface, color: LEDGER_COLORS.ink }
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

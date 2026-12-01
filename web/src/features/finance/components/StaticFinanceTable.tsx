"use client";

import TableCsvExportButton from "@/shared/ui/table-csv-export-button";
import { useTranslation } from "@/i18n/LanguageProvider";
import { EmptyState } from "@/shared/ui/state-message";
import { FinanceRowsTable } from "@/features/finance/components/FinanceRowsTable";
import type { FinanceComplianceStatus, FinanceGrowthStatus } from "@/types/finance";

type StaticFinanceTableProps = {
  title: string;
  showTitle?: boolean;
  rows: Array<Record<string, string | number | null | undefined>>;
  columns?: string[];
  growthStatus?: Array<Record<string, FinanceGrowthStatus | null>>;
  complianceStatus?: Array<Record<string, FinanceComplianceStatus | null>>;
  downloadFilename?: string;
};

const csvClass =
  "inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1";

export function StaticFinanceTable({ title, showTitle = false, rows, columns: columnsProp, growthStatus, complianceStatus, downloadFilename }: StaticFinanceTableProps) {
  const { t } = useTranslation();
  const columns = columnsProp && columnsProp.length > 0 ? columnsProp : rows[0] ? Object.keys(rows[0]) : [];

  return (
    <section className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      {showTitle ? (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-4 py-3">
          <h3 className="text-[13.5px] font-semibold text-cabina-t1">{title}</h3>
          {downloadFilename ? (
            <TableCsvExportButton
              rows={rows as Array<Record<string, unknown>>}
              columns={columns}
              totalRows={rows.length}
              downloadFilename={downloadFilename}
              normalizeFinance
              className={csvClass}
            />
          ) : null}
        </header>
      ) : (
        <p className="sr-only">{title}</p>
      )}
      {!showTitle && downloadFilename ? (
        <div className="flex justify-end px-3 pt-3">
          <TableCsvExportButton
            rows={rows as Array<Record<string, unknown>>}
            columns={columns}
            totalRows={rows.length}
            downloadFilename={downloadFilename}
            normalizeFinance
            className={csvClass}
          />
        </div>
      ) : null}
      {rows.length === 0 ? (
        <EmptyState title={t("finance.board.tableEmptyTitle")} detail={t("finance.board.tableEmptyDetail")} />
      ) : (
        <FinanceRowsTable columns={columns} rows={rows as Array<Record<string, unknown>>} growthStatus={growthStatus} complianceStatus={complianceStatus} />
      )}
    </section>
  );
}

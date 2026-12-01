"use client";

import { useMemo } from "react";
import type { ColDef, ValueFormatterParams } from "ag-grid-community";
import KpiAgGridTablePanel, { type KpiGridRecord } from "@/features/customer-kpi/components/KpiAgGridTablePanel";
import { formatDecimal, formatNumber } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";

type Props = {
  rows: Record<string, unknown>[];
};

function qtyFormatter(params: ValueFormatterParams<KpiGridRecord>): string {
  if (params.value == null || params.value === "") return "";
  const value = Number(params.value);
  return Number.isFinite(value) ? formatNumber(value) : String(params.value);
}

function costFormatter(params: ValueFormatterParams<KpiGridRecord>): string {
  if (params.value == null || params.value === "") return "";
  const value = Number(params.value);
  return Number.isFinite(value) ? formatDecimal(value, 2) : String(params.value);
}

export default function InFullDetailTablePanel({ rows }: Props) {
  const { t } = useTranslation();

  const fetchAll = useMemo(() => async () => rows, [rows]);

  const columnDefs = useMemo<ColDef<KpiGridRecord>[]>(
    () => [
      {
        field: "customer",
        headerName: t("kpi.inFull.fields.customer"),
        flex: 1.1,
        minWidth: 130,
        filter: "agTextColumnFilter",
      },
      {
        field: "orderNumber",
        headerName: t("kpi.inFull.fields.order"),
        minWidth: 120,
        filter: "agTextColumnFilter",
      },
      {
        field: "sku",
        headerName: t("kpi.inFull.fields.sku"),
        minWidth: 110,
        filter: "agTextColumnFilter",
      },
      {
        field: "type",
        headerName: t("kpi.inFull.fields.type"),
        minWidth: 120,
        filter: "agTextColumnFilter",
      },
      {
        field: "qty",
        headerName: t("kpi.inFull.fields.qty"),
        minWidth: 90,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: qtyFormatter,
      },
      {
        field: "cost",
        headerName: t("kpi.inFull.fields.cost"),
        minWidth: 100,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: costFormatter,
      },
      {
        field: "status",
        headerName: t("kpi.inFull.fields.status"),
        minWidth: 110,
        filter: "agTextColumnFilter",
      },
      {
        field: "responsible",
        headerName: t("kpi.inFull.fields.responsible"),
        minWidth: 120,
        filter: "agTextColumnFilter",
      },
      {
        field: "reportDate",
        headerName: t("kpi.inFull.fields.reportDate"),
        minWidth: 120,
        filter: "agTextColumnFilter",
      },
      {
        field: "orderDate",
        headerName: t("kpi.inFull.fields.orderDate"),
        minWidth: 120,
        filter: "agTextColumnFilter",
      },
      {
        field: "despatchDate",
        headerName: t("kpi.inFull.fields.despatchDate"),
        minWidth: 130,
        filter: "agTextColumnFilter",
      },
      {
        field: "resolutionDate",
        headerName: t("kpi.inFull.fields.resolutionDate"),
        minWidth: 130,
        filter: "agTextColumnFilter",
      },
      {
        field: "comments",
        headerName: t("kpi.inFull.fields.comments"),
        flex: 1.4,
        minWidth: 160,
        filter: "agTextColumnFilter",
      },
    ],
    [t],
  );

  const exportColumns = useMemo(
    () => [
      t("kpi.inFull.fields.customer"),
      t("kpi.inFull.fields.order"),
      t("kpi.inFull.fields.sku"),
      t("kpi.inFull.fields.type"),
      t("kpi.inFull.fields.qty"),
      t("kpi.inFull.fields.cost"),
      t("kpi.inFull.fields.status"),
      t("kpi.inFull.fields.responsible"),
      t("kpi.inFull.fields.reportDate"),
      t("kpi.inFull.fields.orderDate"),
      t("kpi.inFull.fields.despatchDate"),
      t("kpi.inFull.fields.resolutionDate"),
      t("kpi.inFull.fields.comments"),
    ],
    [t],
  );

  if (rows.length <= 0) return null;

  return (
    <KpiAgGridTablePanel
      title={t("kpi.outbound.detailInFull")}
      downloadFilename="outbound-detail-in-full.csv"
      totalRows={rows.length}
      fetchAll={fetchAll}
      reloadKey={`${rows.length}:${String(rows[0]?.orderNumber ?? "")}:${String(rows[0]?.sku ?? "")}`}
      columnDefs={columnDefs}
      getRowId={(row) => `${String(row.orderNumber ?? "")}::${String(row.sku ?? "")}`}
      exportColumns={exportColumns}
      mapExportRow={(row) => ({
        [exportColumns[0]]: row.customer ?? "",
        [exportColumns[1]]: row.orderNumber ?? "",
        [exportColumns[2]]: row.sku ?? "",
        [exportColumns[3]]: row.type ?? "",
        [exportColumns[4]]: row.qty ?? "",
        [exportColumns[5]]: row.cost ?? "",
        [exportColumns[6]]: row.status ?? "",
        [exportColumns[7]]: row.responsible ?? "",
        [exportColumns[8]]: row.reportDate ?? "",
        [exportColumns[9]]: row.orderDate ?? "",
        [exportColumns[10]]: row.despatchDate ?? "",
        [exportColumns[11]]: row.resolutionDate ?? "",
        [exportColumns[12]]: row.comments ?? "",
      })}
    />
  );
}

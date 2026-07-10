"use client";

import { useMemo } from "react";
import { AgGridReact } from "ag-grid-react";
import { AllCommunityModule, ModuleRegistry, type ColDef } from "ag-grid-community";
import { formatNumber } from "@/lib/kpiFormat";
import type { OperationalOverviewOrderRow, OperationalOverviewSectionKey } from "@/types/operational-overview";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "./operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

type OperationalOverviewGridProps = {
  sectionKey: OperationalOverviewSectionKey;
  rows: OperationalOverviewOrderRow[];
  labels: Record<string, string>;
};

function dangerCellClass(
  params: { colDef: { field?: string }; data?: OperationalOverviewOrderRow },
  field: "waitingTime" | "pickingTime" | "priority",
): string | undefined {
  const data = params.data;
  if (!data) return undefined;
  if (field === "waitingTime" && data.highlightWaitingTime) return "ops-grid-cell-danger";
  if (field === "pickingTime" && data.highlightPickingTime) return "ops-grid-cell-danger";
  if (field === "priority" && data.highlightPriorityUrgent) return "ops-grid-cell-danger";
  return undefined;
}

function numberFormatter(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "";
  return formatNumber(value);
}

export default function OperationalOverviewGrid({
  sectionKey,
  rows,
  labels,
}: OperationalOverviewGridProps) {
  const columnDefs = useMemo<ColDef<OperationalOverviewOrderRow>[]>(() => {
    const base: ColDef<OperationalOverviewOrderRow>[] = [
      {
        field: "clientShortName",
        headerName: labels.clientShortName,
        minWidth: 130,
        pinned: "left",
      },
      {
        field: "orderNumber",
        headerName: labels.orderNumber,
        minWidth: 150,
        pinned: "left",
      },
      {
        field: "qtySku",
        headerName: labels.qtySku,
        minWidth: 100,
        type: "numericColumn",
        valueFormatter: (p) => numberFormatter(p.value),
      },
      {
        field: "qtyUnits",
        headerName: labels.qtyUnits,
        minWidth: 110,
        type: "numericColumn",
        valueFormatter: (p) => numberFormatter(p.value),
      },
      {
        field: "orderDate",
        headerName: labels.orderDate,
        minWidth: 160,
      },
      {
        field: "requiredDeliveryDate",
        headerName: labels.requiredDeliveryDate,
        minWidth: 160,
      },
      {
        field: "requiredDespatchDate",
        headerName: labels.requiredDespatchDate,
        minWidth: 160,
      },
      {
        field: "waitingTime",
        headerName: labels.waitingTime,
        minWidth: 120,
        cellClass: (p) => dangerCellClass(p, "waitingTime"),
      },
    ];

    if (sectionKey === "in_process") {
      base.push(
        {
          field: "pickingStartTime",
          headerName: labels.pickingStartTime,
          minWidth: 160,
        },
        {
          field: "pickingFinishTime",
          headerName: labels.pickingFinishTime,
          minWidth: 160,
        },
        {
          field: "pickingUser",
          headerName: labels.pickingUser,
          minWidth: 130,
        },
        {
          field: "pickingTime",
          headerName: labels.pickingTime,
          minWidth: 120,
          cellClass: (p) => dangerCellClass(p, "pickingTime"),
        },
      );
    }

    base.push({
      field: "priority",
      headerName: labels.priority,
      minWidth: 130,
      cellClass: (p) => dangerCellClass(p, "priority"),
    });

    return base;
  }, [labels, sectionKey]);

  const defaultColDef = useMemo<ColDef>(
    () => ({
      sortable: true,
      filter: true,
      resizable: true,
      flex: 1,
      minWidth: 110,
    }),
    [],
  );

  const useFixedHeight = rows.length > 12;

  return (
    <div
      className={`ag-theme-alpine-dark ops-overview-grid w-full ${
        useFixedHeight ? "ops-overview-grid--scroll" : ""
      }`}
    >
      <AgGridReact<OperationalOverviewOrderRow>
        rowData={rows}
        columnDefs={columnDefs}
        defaultColDef={defaultColDef}
        animateRows
        suppressCellFocus
        domLayout={useFixedHeight ? "normal" : "autoHeight"}
        headerHeight={40}
        rowHeight={38}
        getRowId={(params) =>
          `${params.data.clientShortName ?? ""}-${params.data.orderNumber ?? ""}-${params.data.status}`
        }
        overlayNoRowsTemplate={`<span class="ops-grid-empty">${labels.noRows}</span>`}
      />
    </div>
  );
}

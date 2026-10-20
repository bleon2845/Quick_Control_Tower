"use client";

import { memo, useMemo } from "react";
import { AgGridReact } from "ag-grid-react";
import { AllCommunityModule, ModuleRegistry } from "ag-grid-community";
import {
  buildFinanceColumnDefs,
  financeDefaultColDef,
  financeRowClassRules,
} from "@/components/finance/financeGridConfig";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/components/operational-overview/operational-overview-grid.css";
import "@/components/finance/finance-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

type FinanceGridProps = {
  rows: Record<string, unknown>[];
  columns: string[];
  emptyLabel?: string;
  onRowClicked?: (row: Record<string, unknown>) => void;
};

function FinanceGridInner({
  rows,
  columns,
  emptyLabel = "No data available.",
  onRowClicked,
}: FinanceGridProps) {
  const columnDefs = useMemo(() => buildFinanceColumnDefs(columns), [columns]);
  const defaultColDef = useMemo(() => financeDefaultColDef, []);
  const rowClassRules = useMemo(() => financeRowClassRules(columns), [columns]);

  if (!columns.length) return null;

  return (
    <div className="ops-table-wrap">
      <div className="ops-overview-grid-scroll">
        <div className="ag-theme-alpine ops-overview-grid w-full">
          <AgGridReact<Record<string, unknown>>
            theme="legacy"
            rowData={rows}
            columnDefs={columnDefs}
            defaultColDef={defaultColDef}
            rowClassRules={rowClassRules}
            animateRows
            suppressCellFocus
            suppressDragLeaveHidesColumns
            suppressFieldDotNotation
            domLayout="autoHeight"
            headerHeight={44}
            rowHeight={38}
            getRowId={(params) =>
              columns.map((col) => String(params.data?.[col] ?? "")).join("|")
            }
            overlayNoRowsTemplate={`<span class="ops-grid-empty">${emptyLabel}</span>`}
            onRowClicked={
              onRowClicked
                ? (event) => {
                    if (event.data) onRowClicked(event.data);
                  }
                : undefined
            }
          />
        </div>
      </div>
    </div>
  );
}

export default memo(FinanceGridInner);

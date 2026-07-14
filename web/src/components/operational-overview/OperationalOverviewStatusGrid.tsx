"use client";

import { memo, useCallback, useEffect, useMemo, useRef } from "react";
import { AgGridReact } from "ag-grid-react";
import {
  AllCommunityModule,
  ModuleRegistry,
  type ColumnMovedEvent,
  type ColumnState,
  type GridApi,
  type GridReadyEvent,
} from "ag-grid-community";
import {
  buildOperationalOverviewColumnDefs,
  operationalOverviewDefaultColDef,
} from "@/components/operational-overview/operationalOverviewGridConfig";
import type {
  OperationalOverviewOrderRow,
  OperationalOverviewSectionKey,
} from "@/types/operational-overview";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";

ModuleRegistry.registerModules([AllCommunityModule]);

type OperationalOverviewStatusGridProps = {
  sectionKey: OperationalOverviewSectionKey;
  rows: OperationalOverviewOrderRow[];
  labels: Record<string, string>;
  emptyLabel: string;
  onColumnStateChange: (state: ColumnState[]) => void;
  registerGridApi: (api: GridApi<OperationalOverviewOrderRow> | null) => void;
};

function OperationalOverviewStatusGridInner({
  sectionKey,
  rows,
  labels,
  emptyLabel,
  onColumnStateChange,
  registerGridApi,
}: OperationalOverviewStatusGridProps) {
  const apiRef = useRef<GridApi<OperationalOverviewOrderRow> | null>(null);

  const columnDefs = useMemo(
    () => buildOperationalOverviewColumnDefs(sectionKey, labels),
    [labels, sectionKey],
  );

  const defaultColDef = useMemo(() => operationalOverviewDefaultColDef, []);

  useEffect(() => {
    return () => registerGridApi(null);
  }, [registerGridApi]);

  const handleGridReady = useCallback(
    (event: GridReadyEvent<OperationalOverviewOrderRow>) => {
      apiRef.current = event.api;
      registerGridApi(event.api);
    },
    [registerGridApi],
  );

  const handleColumnMoved = useCallback(
    (event: ColumnMovedEvent<OperationalOverviewOrderRow>) => {
      if (!event.finished || !event.api) return;
      onColumnStateChange(event.api.getColumnState());
    },
    [onColumnStateChange],
  );

  return (
    <div className="ops-overview-grid-scroll">
      <div className="ag-theme-alpine ops-overview-grid w-full">
        <AgGridReact<OperationalOverviewOrderRow>
        theme="legacy"
        rowData={rows}
        columnDefs={columnDefs}
        defaultColDef={defaultColDef}
        animateRows
        suppressCellFocus
        suppressDragLeaveHidesColumns
        domLayout="autoHeight"
        headerHeight={44}
        rowHeight={38}
        onGridReady={handleGridReady}
        onColumnMoved={handleColumnMoved}
        getRowId={(params) =>
          `${params.data.clientShortName ?? ""}-${params.data.orderNumber ?? ""}-${params.data.status}`
        }
        overlayNoRowsTemplate={`<span class="ops-grid-empty">${emptyLabel}</span>`}
      />
      </div>
    </div>
  );
}

export default memo(OperationalOverviewStatusGridInner);

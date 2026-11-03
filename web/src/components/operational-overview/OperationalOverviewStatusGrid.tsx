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
  type SortChangedEvent,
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
import "./operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

type OperationalOverviewStatusGridProps = {
  sectionKey: OperationalOverviewSectionKey;
  rows: OperationalOverviewOrderRow[];
  labels: Record<string, string>;
  emptyLabel: string;
  onColumnStateChange: (state: ColumnState[]) => void;
  registerGridApi: (api: GridApi<OperationalOverviewOrderRow> | null) => void;
  includeStatus?: boolean;
  resolveStatusLabel?: (status: string) => string;
};

function OperationalOverviewStatusGridInner({
  sectionKey,
  rows,
  labels,
  emptyLabel,
  onColumnStateChange,
  registerGridApi,
  includeStatus,
  resolveStatusLabel,
}: OperationalOverviewStatusGridProps) {
  const apiRef = useRef<GridApi<OperationalOverviewOrderRow> | null>(null);

  const columnDefs = useMemo(
    () =>
      buildOperationalOverviewColumnDefs(sectionKey, labels, {
        includeStatus,
        resolveStatusLabel,
      }),
    [includeStatus, labels, resolveStatusLabel, sectionKey],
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

  const lockingSort = useRef(false);
  const handleSortChanged = useCallback(
    (event: SortChangedEvent<OperationalOverviewOrderRow>) => {
      if (lockingSort.current) return;
      const sorted = event.api
        .getColumnState()
        .filter((column) => column.sort)
        .sort((left, right) => (left.sortIndex ?? 0) - (right.sortIndex ?? 0));
      if (sorted[0]?.colId === "priority" && sorted[0].sort === "asc") return;
      const secondary = sorted.filter((column) => column.colId !== "priority");
      lockingSort.current = true;
      event.api.applyColumnState({
        state: [
          { colId: "priority", sort: "asc", sortIndex: 0 },
          ...secondary.map((column, index) => ({
            colId: column.colId ?? "",
            sort: column.sort,
            sortIndex: index + 1,
          })),
        ],
        defaultState: { sort: null },
      });
      lockingSort.current = false;
    },
    [],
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
        onSortChanged={handleSortChanged}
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

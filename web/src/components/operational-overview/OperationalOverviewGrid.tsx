"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import type { ColumnState, GridApi } from "ag-grid-community";
import { ChevronDown, ChevronRight } from "lucide-react";
import OperationalOverviewStatusGrid from "@/components/operational-overview/OperationalOverviewStatusGrid";
import { groupRowsByStatus } from "@/components/operational-overview/operationalOverviewColumns";
import type {
  OperationalOverviewOrderRow,
  OperationalOverviewSectionKey,
} from "@/types/operational-overview";

import "./operational-overview-grid.css";

type OperationalOverviewGridProps = {
  sectionKey: OperationalOverviewSectionKey;
  rows: OperationalOverviewOrderRow[];
  labels: Record<string, string>;
  resolveStatusLabel: (status: string) => string;
  groupStatusLabel: string;
  ordersLabel: string;
};

export default function OperationalOverviewGrid({
  sectionKey,
  rows,
  labels,
  resolveStatusLabel,
  groupStatusLabel,
  ordersLabel,
}: OperationalOverviewGridProps) {
  const groups = useMemo(() => groupRowsByStatus(rows), [rows]);
  const [collapsedGroups, setCollapsedGroups] = useState<Set<string>>(new Set());
  const [columnState, setColumnState] = useState<ColumnState[] | null>(null);
  const gridApisRef = useRef<Map<string, GridApi<OperationalOverviewOrderRow>>>(new Map());

  const toggleGroup = (status: string) => {
    setCollapsedGroups((current) => {
      const next = new Set(current);
      if (next.has(status)) {
        next.delete(status);
      } else {
        next.add(status);
      }
      return next;
    });
  };

  const registerGridApi = useCallback(
    (status: string, api: GridApi<OperationalOverviewOrderRow> | null) => {
      if (!api) {
        gridApisRef.current.delete(status);
        return;
      }
      gridApisRef.current.set(status, api);
      if (columnState?.length) {
        api.applyColumnState({ state: columnState, applyOrder: true });
      }
    },
    [columnState],
  );

  const handleColumnStateChange = useCallback((state: ColumnState[]) => {
    setColumnState(state);
    gridApisRef.current.forEach((api) => {
      api.applyColumnState({ state, applyOrder: true });
    });
  }, []);

  if (!rows.length) {
    return <p className="ops-grid-empty px-4 py-6 text-center">{labels.noRows}</p>;
  }

  return (
    <div className="ops-table-wrap">
      {groups.map(({ status, rows: groupRows }) => {
        const collapsed = collapsedGroups.has(status);
        const statusLabel = resolveStatusLabel(status);

        return (
          <section key={status} className="ops-status-group">
            <button
              type="button"
              className="ops-table-group-button"
              onClick={() => toggleGroup(status)}
              aria-expanded={!collapsed}
            >
              {collapsed ? (
                <ChevronRight className="h-4 w-4 shrink-0 text-quick-yellow/80" aria-hidden />
              ) : (
                <ChevronDown className="h-4 w-4 shrink-0 text-quick-yellow/80" aria-hidden />
              )}
              <span className="ops-table-group-label">
                {groupStatusLabel}: {statusLabel}
              </span>
              <span className="ops-table-group-meta">
                {groupRows.length.toLocaleString()} {ordersLabel}
              </span>
            </button>

            {!collapsed ? (
              <OperationalOverviewStatusGrid
                sectionKey={sectionKey}
                rows={groupRows}
                labels={labels}
                emptyLabel={labels.noRows}
                onColumnStateChange={handleColumnStateChange}
                registerGridApi={(api) => registerGridApi(status, api)}
              />
            ) : null}
          </section>
        );
      })}
    </div>
  );
}

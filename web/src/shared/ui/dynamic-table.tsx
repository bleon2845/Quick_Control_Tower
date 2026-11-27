"use client";

import { useMemo, useState, type ReactNode } from "react";
import { ChevronLeft, ChevronRight, Download } from "lucide-react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

export type DynamicColumn<Row> = {
  id: string;
  header: string;
  mono?: boolean;
  numeric?: boolean;
  defaultVisible?: boolean;
  render: (row: Row) => string;
  cell?: (row: Row) => ReactNode;
  sortValue: (row: Row) => string | number;
};

export type DynamicView<Row> = {
  id: string;
  label: string;
  match: (row: Row) => boolean;
};

type DynamicTableProps<Row> = {
  rows: Row[];
  columns: DynamicColumn<Row>[];
  views: DynamicView<Row>[];
  rowKey: (row: Row) => string;
  searchLabel: string;
  searchText: (row: Row) => string;
  exportLabel: string;
  exportSelectedLabel: string;
  columnsLabel: string;
  comfortableLabel: string;
  compactLabel: string;
  selectedLabel: string;
  showingLabel: (from: number, to: number, total: number) => string;
  emptyTitle: string;
  emptyDetail: string;
  filters?: { id: string; label: string }[];
  filterMatch?: (row: Row, active: string[]) => boolean;
  previousLabel?: string;
  nextLabel?: string;
  exportName?: string;
  onActivate?: (row: Row) => void;
  activeKey?: string | null;
  rowLabel?: (row: Row) => string;
};

const PAGE_SIZE = 25;

export function DynamicTable<Row>({
  rows,
  columns,
  views,
  rowKey,
  searchLabel,
  searchText,
  exportLabel,
  exportSelectedLabel,
  columnsLabel,
  comfortableLabel,
  compactLabel,
  selectedLabel,
  showingLabel,
  emptyTitle,
  emptyDetail,
  filters = [],
  filterMatch,
  previousLabel = "Previous",
  nextLabel = "Next",
  exportName = "open-receipts.csv",
  onActivate,
  activeKey = null,
  rowLabel,
}: DynamicTableProps<Row>) {
  const [view, setView] = useState(views[0]?.id ?? "all");
  const [query, setQuery] = useState("");
  const [visible, setVisible] = useState(() => new Set(columns.filter((column) => column.defaultVisible !== false).map((column) => column.id)));
  const [chooser, setChooser] = useState(false);
  const [compact, setCompact] = useState(false);
  const [sortId, setSortId] = useState<string | null>(null);
  const [sortAsc, setSortAsc] = useState(true);
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [activeFilters, setActiveFilters] = useState<string[]>([]);

  const shownColumns = columns.filter((column) => visible.has(column.id));
  const filtered = useMemo(() => {
    const active = views.find((item) => item.id === view) ?? views[0];
    const needle = query.trim().toLowerCase();
    const matched = rows.filter(
      (row) =>
        (active ? active.match(row) : true) &&
        (!needle || searchText(row).toLowerCase().includes(needle)) &&
        (activeFilters.length === 0 || !filterMatch || filterMatch(row, activeFilters)),
    );
    if (!sortId) return matched;
    const column = columns.find((item) => item.id === sortId);
    if (!column) return matched;
    return [...matched].sort((left, right) => {
      const a = column.sortValue(left);
      const b = column.sortValue(right);
      const order = a < b ? -1 : a > b ? 1 : 0;
      return sortAsc ? order : -order;
    });
  }, [activeFilters, columns, filterMatch, query, rows, searchText, sortAsc, sortId, view, views]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, pageCount - 1);
  const pageRows = filtered.slice(safePage * PAGE_SIZE, safePage * PAGE_SIZE + PAGE_SIZE);
  const from = filtered.length === 0 ? 0 : safePage * PAGE_SIZE + 1;
  const to = Math.min(filtered.length, (safePage + 1) * PAGE_SIZE);
  const selectedRows = filtered.filter((row) => selected.has(rowKey(row)));

  function toggleSort(id: string) {
    if (sortId === id) setSortAsc((current) => !current);
    else {
      setSortId(id);
      setSortAsc(true);
    }
  }

  function toggleRow(id: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <div className="flex flex-wrap items-center gap-2 border-b border-cabina-b1 px-3" role="tablist">
        {views.map((item) => {
          const count = rows.filter(item.match).length;
          const active = item.id === view;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => {
                setView(item.id);
                setPage(0);
              }}
              className={`h-[38px] border-b-2 px-2 text-[13px] font-medium ${cabinaFocus} ${
                active ? "border-cabina-y text-cabina-t1" : "border-transparent text-cabina-t2"
              }`}
            >
              {item.label} <span className="font-mono text-[11px]">{count.toLocaleString()}</span>
            </button>
          );
        })}
      </div>
      <div className="flex flex-wrap items-center gap-2 px-3 py-2">
        <input
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setPage(0);
          }}
          placeholder={searchLabel}
          aria-label={searchLabel}
          className={`h-8 w-full max-w-[240px] rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`}
        />
        {filters.map((filter) => {
          const on = activeFilters.includes(filter.id);
          return (
            <button
              key={filter.id}
              type="button"
              aria-pressed={on}
              onClick={() => {
                setActiveFilters((current) => (current.includes(filter.id) ? current.filter((id) => id !== filter.id) : [...current, filter.id]));
                setPage(0);
              }}
              className={`inline-flex h-8 items-center rounded-full border px-3 text-[12.5px] font-medium ${cabinaFocus} ${
                on ? "border-cabina-t1 bg-cabina-y text-cabina-on-y" : "border-cabina-b2 bg-cabina-s1 text-cabina-t1"
              }`}
            >
              {filter.label}
            </button>
          );
        })}
        <div className="ml-auto flex items-center gap-2">
          <button type="button" onClick={() => setChooser((current) => !current)} className={toolClass} aria-expanded={chooser}>
            {columnsLabel}
          </button>
          <button type="button" onClick={() => setCompact(false)} className={toolClass} aria-pressed={!compact}>
            {comfortableLabel}
          </button>
          <button type="button" onClick={() => setCompact(true)} className={toolClass} aria-pressed={compact}>
            {compactLabel}
          </button>
          <button type="button" onClick={() => downloadCsv(shownColumns, filtered, exportName)} className={toolClass}>
            <Download className="h-3.5 w-3.5" aria-hidden /> {exportLabel}
          </button>
        </div>
      </div>
      {chooser ? (
        <div className="mx-3 mb-2 flex flex-wrap gap-2 rounded-lg border border-cabina-b1 bg-cabina-s2 p-3">
          {columns.map((column) => (
            <label key={column.id} className="flex items-center gap-1.5 text-[12.5px] text-cabina-t1">
              <input
                type="checkbox"
                checked={visible.has(column.id)}
                onChange={() =>
                  setVisible((current) => {
                    const next = new Set(current);
                    if (next.has(column.id)) next.delete(column.id);
                    else next.add(column.id);
                    return next;
                  })
                }
              />
              {column.header}
            </label>
          ))}
        </div>
      ) : null}
      {selectedRows.length > 0 ? (
        <div className="mx-3 mb-2 flex items-center justify-between rounded-lg bg-cabina-t1 px-3 py-2 text-[13px] text-th-tx">
          <span>
            {selectedRows.length} {selectedLabel}
          </span>
          <button type="button" onClick={() => downloadCsv(shownColumns, selectedRows, exportName)} className={`h-8 rounded-lg bg-cabina-y px-3 font-semibold text-cabina-on-y ${cabinaFocus}`}>
            {exportSelectedLabel}
          </button>
        </div>
      ) : null}
      {filtered.length === 0 ? (
        <div className="px-6 py-10 text-center">
          <p className="text-[13.5px] font-semibold text-cabina-t1">{emptyTitle}</p>
          <p className="mt-1 text-[12.5px] text-cabina-t2">{emptyDetail}</p>
        </div>
      ) : (
        <div className="max-h-[560px] overflow-auto">
          <table className="w-full border-collapse text-[13px]">
            <thead className="sticky top-0 z-[1]">
              <tr className="border-b-2 border-th-accent bg-th-bg text-left text-[12px] font-semibold text-th-accent">
                <th className="h-9 w-10 px-3">
                  <span className="sr-only">{selectedLabel}</span>
                </th>
                {shownColumns.map((column) => {
                  const active = sortId === column.id;
                  return (
                    <th key={column.id} className={`h-9 px-3 ${column.numeric ? "text-right" : ""}`} aria-sort={active ? (sortAsc ? "ascending" : "descending") : "none"}>
                      <button type="button" onClick={() => toggleSort(column.id)} className={`inline-flex items-center gap-1 text-th-accent ${cabinaFocus}`}>
                        {column.header}
                        <span aria-hidden className={active ? "text-th-accent" : "text-th-icon"}>{active && !sortAsc ? "↓" : "↑"}</span>
                      </button>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {pageRows.map((row) => {
                const id = rowKey(row);
                const isSelected = selected.has(id);
                const isActive = activeKey === id;
                return (
                  <tr
                    key={id}
                    tabIndex={onActivate ? 0 : undefined}
                    aria-selected={onActivate ? isActive : undefined}
                    aria-label={rowLabel?.(row)}
                    onClick={(event) => {
                      if (!onActivate) return;
                      if ((event.target as HTMLElement).closest("input, button, a")) return;
                      onActivate(row);
                    }}
                    onKeyDown={(event) => {
                      if (!onActivate || event.target !== event.currentTarget) return;
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        onActivate(row);
                      }
                    }}
                    className={`border-b border-cabina-b1 last:border-0 ${onActivate ? `cursor-pointer ${cabinaFocus}` : ""} ${isSelected || isActive ? "cabina-row-selected" : "hover:bg-cabina-s2"}`}
                  >
                    <td className="px-3">
                      <input type="checkbox" checked={isSelected} onChange={() => toggleRow(id)} aria-label={id} className="h-4 w-4 accent-cabina-y" />
                    </td>
                    {shownColumns.map((column) => (
                      <td key={column.id} className={`whitespace-nowrap px-3 text-cabina-t1 ${compact ? "h-9" : "h-11"} ${column.mono ? "font-mono text-[12px]" : ""} ${column.numeric ? "text-right font-semibold tabular-nums" : ""}`}>
                        {column.cell ? column.cell(row) : column.render(row)}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="flex h-12 items-center justify-between px-3 text-[12.5px] text-cabina-t2">
        <span>{showingLabel(from, to, filtered.length)}</span>
        <div className="flex items-center gap-1">
          <button type="button" className={toolClass} onClick={() => setPage(Math.max(0, safePage - 1))} disabled={safePage === 0} aria-label={previousLabel}>
            <ChevronLeft className="h-4 w-4" aria-hidden />
          </button>
          <span className="rounded-md bg-cabina-t1 px-2 py-1 font-mono text-[11px] text-th-tx">{safePage + 1}</span>
          <button type="button" className={toolClass} onClick={() => setPage(Math.min(pageCount - 1, safePage + 1))} disabled={safePage >= pageCount - 1} aria-label={nextLabel}>
            <ChevronRight className="h-4 w-4" aria-hidden />
          </button>
        </div>
      </div>
    </div>
  );
}

const toolClass = `inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2.5 text-[12.5px] font-medium text-cabina-t1 disabled:opacity-40 ${cabinaFocus}`;

function downloadCsv<Row>(columns: DynamicColumn<Row>[], rows: Row[], exportName: string) {
  const header = columns.map((column) => column.header).join(",");
  const body = rows.map((row) => columns.map((column) => csvCell(column.render(row))).join(",")).join("\n");
  const blob = new Blob([`${header}\n${body}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = exportName;
  link.click();
  URL.revokeObjectURL(url);
}

function csvCell(value: string) {
  return `"${value.replaceAll('"', '""')}"`;
}

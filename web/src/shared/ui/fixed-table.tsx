import type { ReactNode } from "react";

export type FixedColumn<Row> = {
  id: string;
  header: string;
  mono?: boolean;
  numeric?: boolean;
  render: (row: Row) => ReactNode;
};

type FixedTableProps<Row> = {
  rows: Row[];
  columns: FixedColumn<Row>[];
  rowKey: (row: Row) => string;
  selectedKey?: string;
  onSelect?: (key: string) => void;
};

export function FixedTable<Row>({ rows, columns, rowKey, selectedKey, onSelect }: FixedTableProps<Row>) {
  return (
    <div className="max-h-[360px] overflow-auto">
      <table className="w-full border-collapse text-[13px]">
        <thead className="sticky top-0 z-[1]">
          <tr className="border-b-2 border-th-accent bg-th-bg text-left text-[12px] font-semibold text-th-accent">
            {columns.map((column) => (
              <th key={column.id} className={`h-9 px-3 ${column.numeric ? "text-right" : ""}`}>
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const key = rowKey(row);
            const selected = selectedKey === key;
            return (
            <tr
              key={key}
              onClick={onSelect ? () => onSelect(key) : undefined}
              className={`border-b border-cabina-b1 last:border-0 ${selected ? "cabina-row-selected" : "hover:bg-cabina-s2"} ${onSelect ? "cursor-pointer" : ""}`}
            >
              {columns.map((column) => (
                <td
                  key={column.id}
                  className={`h-11 whitespace-nowrap px-3 text-cabina-t1 ${column.mono ? "font-mono text-[12px]" : ""} ${
                    column.numeric ? "text-right font-semibold tabular-nums" : ""
                  }`}
                >
                  {column.render(row)}
                </td>
              ))}
            </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

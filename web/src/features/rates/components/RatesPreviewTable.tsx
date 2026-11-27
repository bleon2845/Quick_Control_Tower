export function RatesPreviewTable({ rows, columns }: { rows: Record<string, unknown>[]; columns: string[] }) {
  if (!rows.length) return null;
  const cols = columns.length ? columns : Object.keys(rows[0] ?? {});
  return (
    <div className="max-h-[360px] overflow-auto">
      <table className="finance-cabina-table w-full border-collapse text-left text-[13px]">
        <thead>
          <tr>
            {cols.map((column) => (
              <th key={column} className="h-9 whitespace-nowrap px-3 text-left text-[12px] font-semibold">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="border-b border-cabina-b1 last:border-0">
              {cols.map((column) => (
                <td key={column} className="h-11 whitespace-nowrap px-3 text-cabina-t1">
                  {row[column] == null ? "" : String(row[column])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

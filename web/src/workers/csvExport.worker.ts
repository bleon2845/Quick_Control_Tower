export type CsvExportMessage = {
  type: "export";
  columns: string[];
  rows: Record<string, unknown>[];
};

export type CsvExportResult = {
  type: "result";
  csv: string;
};

self.onmessage = (event: MessageEvent<CsvExportMessage>) => {
  const { columns, rows } = event.data;
  const header = columns.join(",");
  const body = rows
    .map((row) =>
      columns
        .map((c) => {
          const val = row[c];
          const str = val == null ? "" : String(val);
          return str.includes(",") || str.includes('"') ? `"${str.replace(/"/g, '""')}"` : str;
        })
        .join(","),
    )
    .join("\n");
  const csv = [header, body].join("\n");
  self.postMessage({ type: "result", csv } satisfies CsvExportResult);
};

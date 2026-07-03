import { buildCsv, type CsvExportMessage, type CsvExportResult } from "@/lib/csvFormat";

export type { CsvExportMessage, CsvExportResult };

self.onmessage = (event: MessageEvent<CsvExportMessage>) => {
  const { columns, rows } = event.data;
  const csv = buildCsv(columns, rows);
  self.postMessage({ type: "result", csv } satisfies CsvExportResult);
};

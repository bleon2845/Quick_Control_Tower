"use client";

import { useCallback, useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import KpiAgGridTablePanel, { type KpiGridRecord } from "@/features/customer-kpi/components/KpiAgGridTablePanel";
import OnTimeClaimForm, { ON_TIME_RESPONSIBLE_OPTIONS } from "@/features/customer-kpi/components/OnTimeClaimForm";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiListKpiOnTimeLate, apiSaveKpiOnTimeJustification } from "@/features/customer-kpi/api";
import type { KpiFilterState } from "@/types/kpi";
import type { OnTimeJustificationPayload, OnTimeLateRow, OnTimeStream } from "@/types/kpi-on-time";

type OnTimeSettingsSectionProps = {
  stream: OnTimeStream;
  filters: KpiFilterState;
  filtersReady: boolean;
  refreshNonce: number;
};

function orderNumberFromRow(stream: OnTimeStream, row: OnTimeLateRow): string {
  if (stream === "inbound") return String(row.ID ?? row.orderNumber ?? "").trim();
  return String(row.ORDERNUMBER ?? row.orderNumber ?? "").trim();
}

function customerFromRow(row: OnTimeLateRow, client: string): string {
  const company = String(row.COMPANYNAME ?? row.customer ?? "").trim();
  if (company) return company;
  return client && client !== "All" ? client : "";
}

function emptyJustification(
  row: OnTimeLateRow,
  stream: OnTimeStream,
  client: string,
): OnTimeJustificationPayload {
  return {
    orderNumber: orderNumberFromRow(stream, row),
    customer: customerFromRow(row, client),
    novedad: String(row.NOVEDAD ?? ""),
    responsible: String(row.RESPONSIBLE || ON_TIME_RESPONSIBLE_OPTIONS[0]),
    observation: String(row.OBSERVATION ?? ""),
  };
}

export default function OnTimeSettingsSection({
  stream,
  filters,
  filtersReady,
  refreshNonce,
}: OnTimeSettingsSectionProps) {
  const { t } = useTranslation();
  const [form, setForm] = useState<OnTimeJustificationPayload | null>(null);
  const [selectedRow, setSelectedRow] = useState<OnTimeLateRow | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [totalRows, setTotalRows] = useState(0);
  const [localNonce, setLocalNonce] = useState(0);

  const saveMutation = useMutation({
    mutationFn: (payload: OnTimeJustificationPayload) => apiSaveKpiOnTimeJustification(null, stream, payload),
    onSuccess: () => {
      setFeedback({ type: "success", text: t("kpi.onTime.justificationSaved") });
      setForm(null);
      setSelectedRow(null);
      setLocalNonce((value) => value + 1);
    },
    onError: (error: unknown) => {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.onTime.saveError"),
      });
    },
  });

  const fetchPage = useCallback(
    async (page: number, pageSize: number, signal: AbortSignal) => {
      if (!filtersReady) {
        setTotalRows(0);
        return { rows: [], totalRows: 0, page, pageSize, totalPages: 0 };
      }
      const result = await apiListKpiOnTimeLate(null, stream, filters, page, pageSize, signal);
      setTotalRows(result.totalRows ?? 0);
      return result;
    },
    [filters, filtersReady, stream],
  );

  const fetchAllForExport = useCallback(
    (signal: AbortSignal) =>
      fetchAllTablePages(
        totalRows,
        (page, pageSize, exportSignal) => apiListKpiOnTimeLate(null, stream, filters, page, pageSize, exportSignal),
        signal,
      ),
    [filters, stream, totalRows],
  );

  const openRow = useCallback(
    (row: KpiGridRecord) => {
      const lateRow = row as OnTimeLateRow;
      setSelectedRow(lateRow);
      setForm(emptyJustification(lateRow, stream, filters.client));
      setFeedback(null);
    },
    [filters.client, stream],
  );

  const orderLabel = useMemo(() => {
    if (!selectedRow) return "";
    const orderNumber = orderNumberFromRow(stream, selectedRow);
    const prefix = stream === "inbound" ? t("kpi.onTime.fields.asn") : t("kpi.onTime.fields.order");
    return `${prefix} ${orderNumber}`;
  }, [selectedRow, stream, t]);

  const title = stream === "inbound" ? t("kpi.onTime.lateAsns") : t("kpi.outbound.lateOnTime");
  const reloadKey = `${stream}|${filters.year}|${filters.month}|${filters.client}|${refreshNonce}|${localNonce}`;

  if (!filtersReady) {
    return (
      <section>
        <p className="rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-4 py-10 text-center text-sm text-cabina-t3">
          {t("kpi.settings.selectAllFilters")}
        </p>
      </section>
    );
  }

  return (
    <section>
      {feedback && (
        <div
          className={`mb-4 rounded-lg border px-4 py-3 text-sm ${
            feedback.type === "success"
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
              : "border-red-500/30 bg-red-500/10 text-red-300"
          }`}
        >
          {feedback.text}
        </div>
      )}

      <KpiAgGridTablePanel
        title={title}
        downloadFilename={stream === "inbound" ? "late_asns.csv" : "late_ontime_orders.csv"}
        totalRows={totalRows}
        reloadKey={reloadKey}
        fetchPage={fetchPage}
        fetchAllForExport={fetchAllForExport}
        defaultOpen
        hideWhenEmpty={false}
        onRowClicked={openRow}
      />

      {form ? (
        <OnTimeClaimForm
          form={form}
          orderLabel={orderLabel}
          submitting={saveMutation.isPending}
          onFormChange={setForm}
          onSubmit={() => saveMutation.mutate(form)}
          onCancel={() => {
            if (saveMutation.isPending) return;
            setForm(null);
            setSelectedRow(null);
          }}
        />
      ) : null}
    </section>
  );
}

"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Download, Loader2, Upload } from "lucide-react";
import RatesModuleFrame from "@/components/rates/RatesModuleFrame";
import {
  apiDownloadRatesRunExport,
  apiDownloadRatesTemplate,
  apiGetRatesMeta,
  apiPreviewRatesFile,
  apiValidateFedEx,
} from "@/lib/api";
import {
  ratesQuoteImmediateStream,
  ratesReplaceMasterStream,
  ratesWeeklyQuoteStream,
} from "@/lib/ratesStream";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import type {
  CarrierFilter,
  RatesImmediateComplete,
  RatesOperationMode,
  RatesPreviewResult,
  RatesProgressEvent,
} from "@/types/rates";

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function ProgressBar({ done, total, message }: { done: number; total: number; message?: string }) {
  const pct = total > 0 ? Math.min(100, Math.round((done / total) * 100)) : 0;
  return (
    <div className="space-y-2">
      {message ? <p className="text-sm text-quick-gray-light">{message}</p> : null}
      <div className="h-2 overflow-hidden rounded-full bg-white/10">
        <div
          className="h-full rounded-full bg-quick-yellow transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>
      <p className="text-xs text-quick-gray-light">
        {done.toLocaleString()} / {total.toLocaleString()} ({pct}%)
      </p>
    </div>
  );
}

function DataPreviewTable({ rows, columns }: { rows: Record<string, unknown>[]; columns: string[] }) {
  if (!rows.length) return null;
  const cols = columns.length ? columns : Object.keys(rows[0] ?? {});
  return (
    <div className="overflow-x-auto rounded-xl border border-white/10">
      <table className="min-w-full text-left text-sm text-quick-gray-light">
        <thead className="bg-white/5 text-xs uppercase tracking-wide text-white">
          <tr>
            {cols.map((col) => (
              <th key={col} className="px-3 py-2 font-medium">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr key={idx} className="border-t border-white/5">
              {cols.map((col) => (
                <td key={col} className="px-3 py-2 whitespace-nowrap">
                  {row[col] == null ? "" : String(row[col])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function RatesPage() {
  const { t } = useTranslation();
  const { isAuthenticated } = useAuth();
  const queryClient = useQueryClient();

  const [carrierFilter, setCarrierFilter] = useState<CarrierFilter>("Todos");
  const [operationMode, setOperationMode] = useState<RatesOperationMode>("immediate");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<RatesPreviewResult | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const [progress, setProgress] = useState<RatesProgressEvent | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [immediateResult, setImmediateResult] = useState<RatesImmediateComplete | null>(null);

  const [fedexOpen, setFedexOpen] = useState(false);
  const [fedexLoading, setFedexLoading] = useState(false);
  const [fedexMessage, setFedexMessage] = useState<string | null>(null);

  const [weeklyOpen, setWeeklyOpen] = useState(false);
  const [weeklyLoading, setWeeklyLoading] = useState(false);
  const [weeklyMessage, setWeeklyMessage] = useState<string | null>(null);

  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [exportLoading, setExportLoading] = useState(false);

  const metaQuery = useQuery({
    queryKey: ["rates-meta"],
    queryFn: () => apiGetRatesMeta(),
    enabled: isAuthenticated,
  });

  const runs = metaQuery.data?.runs ?? [];
  const selectedRun = useMemo(
    () => runs.find((run) => run.id === selectedRunId) ?? runs[0] ?? null,
    [runs, selectedRunId],
  );

  useEffect(() => {
    if (runs.length && selectedRunId == null) {
      setSelectedRunId(runs[0].id);
    }
  }, [runs, selectedRunId]);

  const invalidateMeta = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["rates-meta"] });
  }, [queryClient]);

  const handleTemplateDownload = useCallback(async () => {
    if (!isAuthenticated) return;
    const blob = await apiDownloadRatesTemplate();
    downloadBlob(blob, "easypost_rates_plantilla.xlsx");
  }, [isAuthenticated]);

  const handleFileChange = useCallback(
    async (file: File | null) => {
      setSelectedFile(file);
      setPreview(null);
      setPreviewError(null);
      setImmediateResult(null);
      setActionError(null);
      if (!file || !isAuthenticated) return;

      setPreviewLoading(true);
      try {
        const result = await apiPreviewRatesFile(null, file);
        setPreview(result);
      } catch (err) {
        setPreviewError(err instanceof Error ? err.message : t("rates.previewFailed"));
      } finally {
        setPreviewLoading(false);
      }
    },
    [isAuthenticated, t],
  );

  const runSseAction = useCallback(
    async (
      runner: (
        onEvent: (event: "progress" | "complete" | "error", data: unknown) => void,
      ) => Promise<void>,
      onComplete?: (data: unknown) => void,
    ) => {
      if (!isAuthenticated) return;
      setActionLoading(true);
      setActionError(null);
      setProgress(null);
      setImmediateResult(null);

      try {
        await runner((event, data) => {
          if (event === "progress") {
            setProgress(data as RatesProgressEvent);
          }
          if (event === "error") {
            const message = (data as { message?: string }).message ?? t("rates.actionFailed");
            setActionError(message);
          }
          if (event === "complete") {
            onComplete?.(data);
            invalidateMeta();
          }
        });
      } catch (err) {
        setActionError(err instanceof Error ? err.message : t("rates.actionFailed"));
      } finally {
        setActionLoading(false);
        setProgress(null);
      }
    },
    [isAuthenticated, t, invalidateMeta],
  );

  const handlePrimaryAction = useCallback(async () => {
    if (!selectedFile) return;

    if (operationMode === "master") {
      await runSseAction(
        (onEvent) => ratesReplaceMasterStream(null, selectedFile, onEvent),
        () => {
          setWeeklyMessage(t("rates.masterUpdated"));
        },
      );
      return;
    }

    await runSseAction(
      (onEvent) => ratesQuoteImmediateStream(null, selectedFile, carrierFilter, onEvent),
      (data) => setImmediateResult(data as RatesImmediateComplete),
    );
  }, [selectedFile, operationMode, carrierFilter, isAuthenticated, runSseAction, t]);

  const handleWeeklyQuote = useCallback(async () => {
    if (!isAuthenticated) return;
    setWeeklyLoading(true);
    setWeeklyMessage(null);
    setProgress(null);

    try {
      await ratesWeeklyQuoteStream(null, carrierFilter, (event, data) => {
        if (event === "progress") setProgress(data as RatesProgressEvent);
        if (event === "error") {
          setWeeklyMessage((data as { message?: string }).message ?? t("rates.actionFailed"));
        }
        if (event === "complete") {
          const result = data as { runId: number; inputRowCount: number; quoteRowCount: number };
          setWeeklyMessage(
            `${t("rates.weeklySuccess")} #${result.runId}: ${result.inputRowCount.toLocaleString()} ${t("rates.entries")}, ${result.quoteRowCount.toLocaleString()} ${t("rates.quoteRows")}.`,
          );
          invalidateMeta();
        }
      });
    } catch (err) {
      setWeeklyMessage(err instanceof Error ? err.message : t("rates.actionFailed"));
    } finally {
      setWeeklyLoading(false);
      setProgress(null);
    }
  }, [isAuthenticated, carrierFilter, t, invalidateMeta]);

  const handleFedexValidate = useCallback(async () => {
    if (!isAuthenticated) return;
    setFedexLoading(true);
    setFedexMessage(null);
    try {
      const result = await apiValidateFedEx();
      setFedexMessage(
        result.status === "FOUND" ? t("rates.fedexFound") : t("rates.fedexNotFound"),
      );
    } catch (err) {
      setFedexMessage(err instanceof Error ? err.message : t("rates.actionFailed"));
    } finally {
      setFedexLoading(false);
    }
  }, [isAuthenticated, t]);

  const handleExportRun = useCallback(async () => {
    if (!isAuthenticated || !selectedRun) return;
    setExportLoading(true);
    try {
      const blob = await apiDownloadRatesRunExport(null, selectedRun.id);
      downloadBlob(blob, `easypost_cotizacion_run_${selectedRun.id}.xlsx`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : t("rates.exportFailed"));
    } finally {
      setExportLoading(false);
    }
  }, [isAuthenticated, selectedRun, t]);

  const handleExportImmediate = useCallback(async () => {
    if (!isAuthenticated || !immediateResult) return;
    setExportLoading(true);
    try {
      const blob = await apiDownloadRatesRunExport(null, immediateResult.runId);
      downloadBlob(blob, immediateResult.exportFilename);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : t("rates.exportFailed"));
    } finally {
      setExportLoading(false);
    }
  }, [isAuthenticated, immediateResult, t]);

  if (metaQuery.isError) {
    return (
      <RatesModuleFrame>
        <p className="text-red-400">{t("rates.dbError")}</p>
      </RatesModuleFrame>
    );
  }

  return (
    <RatesModuleFrame>
      <div className="grid gap-8 lg:grid-cols-[240px_1fr]">
        <aside className="space-y-4 rounded-2xl border border-white/10 bg-white/5 p-4">
          <div>
            <p className="text-xs uppercase tracking-wide text-quick-gray-light">{t("rates.masterRows")}</p>
            <p className="font-display text-2xl font-bold text-white">
              {metaQuery.isLoading ? "…" : (metaQuery.data?.masterRowCount ?? 0).toLocaleString()}
            </p>
          </div>
          <div>
            <label className="mb-2 block text-sm text-quick-gray-light" htmlFor="carrier-filter">
              {t("rates.carrierFilter")}
            </label>
            <select
              id="carrier-filter"
              value={carrierFilter}
              onChange={(e) => setCarrierFilter(e.target.value as CarrierFilter)}
              className="w-full rounded-lg border border-white/10 bg-quick-navy px-3 py-2 text-sm text-white"
            >
              <option value="Todos">{t("rates.carrierAll")}</option>
              <option value="FedEx">FedEx</option>
            </select>
          </div>
        </aside>

        <div className="space-y-8">
          <section className="rounded-2xl border border-white/10 bg-white/5 p-6">
            <h2 className="text-lg font-semibold text-white">{t("rates.templateTitle")}</h2>
            <p className="mt-2 text-sm text-quick-gray-light">{t("rates.templateHint")}</p>
            <button
              type="button"
              onClick={() => void handleTemplateDownload()}
              className="mt-4 inline-flex items-center gap-2 rounded-lg bg-quick-yellow px-4 py-2 text-sm font-semibold text-quick-navy"
            >
              <Download className="h-4 w-4" />
              {t("rates.downloadTemplate")}
            </button>
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/5 p-6">
            <button
              type="button"
              className="flex w-full items-center justify-between text-left"
              onClick={() => setFedexOpen((open) => !open)}
            >
              <h2 className="text-lg font-semibold text-white">{t("rates.fedexTitle")}</h2>
              {fedexOpen ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
            </button>
            {fedexOpen ? (
              <div className="mt-4 space-y-3">
                <button
                  type="button"
                  disabled={fedexLoading}
                  onClick={() => void handleFedexValidate()}
                  className="rounded-lg border border-white/20 px-4 py-2 text-sm text-white disabled:opacity-50"
                >
                  {fedexLoading ? <Loader2 className="inline h-4 w-4 animate-spin" /> : t("rates.validateFedex")}
                </button>
                {fedexMessage ? <p className="text-sm text-quick-gray-light">{fedexMessage}</p> : null}
              </div>
            ) : null}
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/5 p-6">
            <button
              type="button"
              className="flex w-full items-center justify-between text-left"
              onClick={() => setWeeklyOpen((open) => !open)}
            >
              <h2 className="text-lg font-semibold text-white">{t("rates.weeklyTitle")}</h2>
              {weeklyOpen ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
            </button>
            {weeklyOpen ? (
              <div className="mt-4 space-y-4">
                <p className="text-sm text-quick-gray-light">{t("rates.weeklyHint")}</p>
                <button
                  type="button"
                  disabled={weeklyLoading}
                  onClick={() => void handleWeeklyQuote()}
                  className="rounded-lg border border-white/20 px-4 py-2 text-sm text-white disabled:opacity-50"
                >
                  {weeklyLoading ? <Loader2 className="inline h-4 w-4 animate-spin" /> : t("rates.runWeekly")}
                </button>
                {progress && weeklyLoading ? <ProgressBar {...progress} /> : null}
                {weeklyMessage ? <p className="text-sm text-quick-gray-light">{weeklyMessage}</p> : null}
              </div>
            ) : null}
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/5 p-6 space-y-6">
            <div>
              <h2 className="text-lg font-semibold text-white">{t("rates.operationTitle")}</h2>
              <div className="mt-4 flex flex-wrap gap-4">
                <label className="flex items-center gap-2 text-sm text-quick-gray-light">
                  <input
                    type="radio"
                    name="operation-mode"
                    checked={operationMode === "immediate"}
                    onChange={() => setOperationMode("immediate")}
                  />
                  {t("rates.modeImmediate")}
                </label>
                <label className="flex items-center gap-2 text-sm text-quick-gray-light">
                  <input
                    type="radio"
                    name="operation-mode"
                    checked={operationMode === "master"}
                    onChange={() => setOperationMode("master")}
                  />
                  {t("rates.modeMaster")}
                </label>
              </div>
            </div>

            <label className="flex cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-white/20 bg-quick-navy/40 px-6 py-10 text-center">
              <Upload className="h-8 w-8 text-quick-yellow" />
              <span className="text-sm text-quick-gray-light">{t("rates.uploadHint")}</span>
              <input
                type="file"
                accept=".xlsx,.xls,.csv"
                className="hidden"
                onChange={(e) => void handleFileChange(e.target.files?.[0] ?? null)}
              />
            </label>

            {selectedFile ? (
              <p className="text-sm text-quick-gray-light">
                {t("rates.selectedFile")}: <span className="text-white">{selectedFile.name}</span>
              </p>
            ) : null}

            {previewLoading ? (
              <p className="flex items-center gap-2 text-sm text-quick-gray-light">
                <Loader2 className="h-4 w-4 animate-spin" />
                {t("rates.previewLoading")}
              </p>
            ) : null}
            {previewError ? <p className="text-sm text-red-400">{previewError}</p> : null}
            {preview ? (
              <div className="space-y-3">
                <p className="text-sm text-white">
                  {t("rates.rowCount")}: <strong>{preview.rowCount.toLocaleString()}</strong>
                </p>
                <DataPreviewTable rows={preview.preview} columns={preview.columns} />
              </div>
            ) : null}

            {operationMode === "master" && preview ? (
              <p className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-100">
                {t("rates.masterWarning")}
              </p>
            ) : null}

            {progress && actionLoading ? <ProgressBar {...progress} /> : null}
            {actionError ? <p className="text-sm text-red-400">{actionError}</p> : null}

            {preview ? (
              <button
                type="button"
                disabled={actionLoading}
                onClick={() => void handlePrimaryAction()}
                className="inline-flex items-center gap-2 rounded-lg bg-quick-yellow px-4 py-2 text-sm font-semibold text-quick-navy disabled:opacity-50"
              >
                {actionLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                {operationMode === "master" ? t("rates.updateMaster") : t("rates.runImmediate")}
              </button>
            ) : null}

            {immediateResult ? (
              <div className="space-y-4 border-t border-white/10 pt-6">
                <h3 className="text-base font-semibold text-white">{t("rates.resultTitle")}</h3>
                <p className="text-sm text-quick-gray-light">
                  {t("rates.savedRun").replace("{runId}", String(immediateResult.runId))}
                </p>
                <DataPreviewTable
                  rows={immediateResult.preview}
                  columns={immediateResult.preview[0] ? Object.keys(immediateResult.preview[0]) : []}
                />
                <button
                  type="button"
                  disabled={exportLoading}
                  onClick={() => void handleExportImmediate()}
                  className="inline-flex items-center gap-2 rounded-lg border border-white/20 px-4 py-2 text-sm text-white"
                >
                  <Download className="h-4 w-4" />
                  {t("rates.downloadResult")}
                </button>
              </div>
            ) : null}
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/5 p-6 space-y-4">
            <h2 className="text-lg font-semibold text-white">{t("rates.savedQuotesTitle")}</h2>
            {runs.length === 0 ? (
              <p className="text-sm text-quick-gray-light">{t("rates.noRuns")}</p>
            ) : (
              <>
                <select
                  value={selectedRun?.id ?? ""}
                  onChange={(e) => setSelectedRunId(Number(e.target.value))}
                  className="w-full rounded-lg border border-white/10 bg-quick-navy px-3 py-2 text-sm text-white"
                >
                  {runs.map((run) => (
                    <option key={run.id} value={run.id}>
                      {run.label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={exportLoading || !selectedRun}
                  onClick={() => void handleExportRun()}
                  className="inline-flex items-center gap-2 rounded-lg border border-white/20 px-4 py-2 text-sm text-white disabled:opacity-50"
                >
                  <Download className="h-4 w-4" />
                  {t("rates.downloadRun")}
                </button>
              </>
            )}
          </section>
        </div>
      </div>
    </RatesModuleFrame>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Download, Loader2, Upload } from "lucide-react";
import FinanceAnalysisProgress from "@/components/finance/FinanceAnalysisProgress";
import {
  apiCommitFinanceBudget,
  apiCommitFinanceCustomer,
  apiCommitFinanceNewCustomer,
  apiDownloadFinanceTemplate,
  apiGetFinanceMeta,
  apiGetFinanceUploadStatus,
  apiInvalidateFinanceCache,
  apiRefreshFinanceQbAnalytics,
  apiRunFinanceAnalysis,
  apiUploadFinanceFile,
  FinanceAnalysisRunError,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceAnalysisResult, FinanceMeta, FinanceUploadStatus } from "@/types/finance";

type UploadSlotProps = {
  label: string;
  accept: string;
  disabled?: boolean;
  hint?: string;
  loaded?: boolean;
  rows?: number;
  onUpload: (file: File) => Promise<void>;
  loading?: boolean;
  justLoadedRows?: number | null;
};

function UploadSlot({
  label,
  accept,
  disabled,
  hint,
  loaded,
  rows,
  onUpload,
  loading,
  justLoadedRows,
}: UploadSlotProps) {
  const showLoadedMessage = loading || justLoadedRows != null || loaded;
  const loadedCount = justLoadedRows ?? rows ?? 0;

  return (
    <div className="glass-card p-4">
      <p className="mb-2 text-sm font-semibold text-white">{label}</p>
      {hint && <p className="mb-2 text-xs text-quick-gray-light">{hint}</p>}

      {showLoadedMessage ? (
        <div className="flex min-h-[40px] items-center gap-2 rounded-lg border border-white/10 bg-quick-black/40 px-3 py-2.5 text-xs">
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 shrink-0 animate-spin text-quick-yellow" />
              <span className="text-quick-gray-light">Uploading…</span>
            </>
          ) : (
            <span className="font-semibold text-emerald-400">
              Loaded: {loadedCount.toLocaleString()} rows
            </span>
          )}
        </div>
      ) : (
        <label
          className={`inline-flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs font-semibold transition hover:bg-white/5 ${
            disabled ? "pointer-events-none opacity-40" : ""
          }`}
        >
          <Upload className="h-4 w-4" />
          Choose file
          <input
            type="file"
            accept={accept}
            className="hidden"
            disabled={disabled}
            onChange={async (e) => {
              const file = e.target.files?.[0];
              if (file) await onUpload(file);
              e.target.value = "";
            }}
          />
        </label>
      )}

      {!loading && showLoadedMessage && (
        <label
          className={`mt-2 inline-flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs font-semibold text-quick-gray-light transition hover:bg-white/5 ${
            disabled ? "pointer-events-none opacity-40" : ""
          }`}
        >
          <Upload className="h-3.5 w-3.5" />
          Replace file
          <input
            type="file"
            accept={accept}
            className="hidden"
            disabled={disabled}
            onChange={async (e) => {
              const file = e.target.files?.[0];
              if (file) await onUpload(file);
              e.target.value = "";
            }}
          />
        </label>
      )}
    </div>
  );
}

function RulesExpander() {
  const [open, setOpen] = useState(false);
  const { t } = useTranslation();
  return (
    <div className="glass-card overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-white/5"
      >
        <span className="text-sm font-semibold text-white">{t("finance.summaryRules")}</span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>
      {open && (
        <div className="border-t border-white/5 px-4 py-3 text-xs text-quick-gray-light">
          <ul className="list-disc space-y-1 pl-4">
            <li>BUDGET: budget table by BL, month and analysis year.</li>
            <li>FACTURADO: sum of Amount by Business Line from QuickBooks register.</li>
            <li>QuickApp: APROBADO / FINALIZADO / EN EJECUCIÓN columns.</li>
            <li>Primus: LTL and FTL modes mapped to business lines; excludes invoiced/canceled.</li>
            <li>TOTAL ACUMULADO: FACTURADO + APROBADO + FINALIZADO + EN EJECUCIÓN.</li>
          </ul>
        </div>
      )}
    </div>
  );
}

export default function FinancesSettingsPage() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [year, setYear] = useState(new Date().getFullYear());
  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [syncFullFile, setSyncFullFile] = useState(false);
  const [uploading, setUploading] = useState<string | null>(null);
  const [uploadedRows, setUploadedRows] = useState<Record<string, number>>({});
  const [running, setRunning] = useState(false);
  const [analysisResult, setAnalysisResult] = useState<FinanceAnalysisResult | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [committing, setCommitting] = useState<
    "budget" | "customer" | "newcustomer" | "qb-analytics" | null
  >(null);

  const metaQuery = useQuery({
    queryKey: ["finance", "meta"],
    enabled: isAuthenticated && !authLoading,
    queryFn: () => apiGetFinanceMeta(),
  });

  const statusQuery = useQuery({
    queryKey: ["finance", "uploads"],
    enabled: isAuthenticated && !authLoading,
    queryFn: () => apiGetFinanceUploadStatus(),
    refetchInterval: 30_000,
  });

  const meta = metaQuery.data as FinanceMeta | undefined;
  const status = statusQuery.data as FinanceUploadStatus | undefined;

  useEffect(() => {
    if (meta?.defaultPeriod) {
      setYear(meta.defaultPeriod.year);
      setMonth(meta.defaultPeriod.month);
    }
  }, [meta?.defaultPeriod]);

  const refreshStatus = useCallback(async () => {
    await queryClient.invalidateQueries({ queryKey: ["finance", "uploads"] });
  }, [queryClient]);

  const handleUpload = useCallback(
    async (kind: string, file: File) => {
      if (!isAuthenticated) return;
      setUploading(kind);
      setActionError(null);
      try {
        const res = await apiUploadFinanceFile(null, kind, file);
        setUploadedRows((prev) => ({ ...prev, [kind]: res.rows ?? 0 }));
        await refreshStatus();
      } catch (e) {
        setActionError(e instanceof Error ? e.message : "Upload failed");
      } finally {
        setUploading(null);
      }
    },
    [isAuthenticated, refreshStatus],
  );

  const handleAnalysis = useCallback(async () => {
    if (!isAuthenticated || !meta) return;
    const period = meta.periods.find((p) => p.year === year && p.month === month);
    setRunning(true);
    setAnalysisError(null);
    setAnalysisResult(null);
    setActionError(null);
    setActionSuccess(null);
    try {
      const res = await apiRunFinanceAnalysis(null, {
        year,
        month,
        periodLabel: period?.label ?? `${month}/${year}`,
        syncFullFile,
      });
      setAnalysisResult(res);
      await apiInvalidateFinanceCache();
      await queryClient.invalidateQueries({ queryKey: ["finance"] });
      await refreshStatus();
    } catch (e) {
      if (e instanceof FinanceAnalysisRunError) {
        setAnalysisError(e.detail.message);
        if (e.detail.pipeline) {
          setAnalysisResult({
            ok: false,
            insertedQuickbooks: 0,
            pipeline: e.detail.pipeline,
            log: [],
            customerMissingCount: 0,
          });
        }
        await refreshStatus();
      } else {
        setAnalysisError(e instanceof Error ? e.message : "Analysis failed");
      }
    } finally {
      setRunning(false);
    }
  }, [isAuthenticated, meta, year, month, syncFullFile, queryClient, refreshStatus]);

  const downloadTemplate = useCallback(
    async (kind: string, filename: string) => {
      if (!isAuthenticated) return;
      const blob = await apiDownloadFinanceTemplate(null, kind);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    },
    [isAuthenticated],
  );

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const bjOk = status?.blueJay.loaded;
  const qlOk = status?.quickLogistics.loaded;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white">{t("finance.settingsTitle")}</h2>
        <p className="mt-1 text-sm text-quick-gray-light">{t("finance.settingsSubtitle")}</p>
      </div>

      {actionError && (
        <div className="glass-card border-red-400/30 p-4 text-sm text-red-300">{actionError}</div>
      )}
      {actionSuccess && (
        <div className="glass-card border-green-400/30 p-4 text-sm text-green-300">{actionSuccess}</div>
      )}
      {(status?.messages?.length ?? 0) > 0 && (
        <div className="glass-card p-4 text-sm text-quick-gray-light">
          {status!.messages!.map((msg, index) => (
            <p key={`status-msg-${index}`}>{msg}</p>
          ))}
        </div>
      )}

      <section>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-quick-yellow">
          {t("finance.systemFiles")}
        </h3>
        <div className="grid gap-4 md:grid-cols-3">
          <UploadSlot
            label="Blue Jay Trucking"
            accept=".csv,.xlsx,.xls"
            loaded={status?.blueJay.loaded}
            rows={status?.blueJay.rows}
            justLoadedRows={uploadedRows.blue_jay ?? null}
            loading={uploading === "blue_jay"}
            onUpload={(f) => handleUpload("blue_jay", f)}
          />
          <UploadSlot
            label="Quick Logistics"
            accept=".csv,.xlsx,.xls"
            disabled={!bjOk}
            hint={!bjOk ? "Load Blue Jay first." : undefined}
            loaded={status?.quickLogistics.loaded}
            rows={status?.quickLogistics.rows}
            justLoadedRows={uploadedRows.quick_logistics ?? null}
            loading={uploading === "quick_logistics"}
            onUpload={(f) => handleUpload("quick_logistics", f)}
          />
          <UploadSlot
            label="Primus"
            accept=".csv,.xlsx,.xls,.txt"
            disabled={!qlOk}
            hint={!qlOk ? "Load Quick Logistics first." : undefined}
            loaded={status?.primus.loaded}
            rows={status?.primus.rows}
            justLoadedRows={uploadedRows.primus ?? null}
            loading={uploading === "primus"}
            onUpload={(f) => handleUpload("primus", f)}
          />
        </div>
      </section>

      <RulesExpander />

      <section className="glass-card p-4">
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-quick-yellow">
          {t("finance.runAnalysis")}
        </h3>
        <label className="mb-3 block text-xs text-quick-gray-light">
          Analysis Month
          <select
            value={`${year}-${month}`}
            onChange={(e) => {
              const [y, m] = e.target.value.split("-").map(Number);
              setYear(y);
              setMonth(m);
            }}
            className="mt-1 w-full rounded-lg border border-white/10 bg-quick-black px-3 py-2 text-sm text-white sm:max-w-md"
          >
            {(meta?.periods ?? []).map((p) => (
              <option key={p.label} value={`${p.year}-${p.month}`}>
                {p.label}
              </option>
            ))}
          </select>
        </label>

        <label className="mb-4 flex items-start gap-2 text-xs text-quick-gray-light sm:max-w-xl">
          <input
            type="checkbox"
            checked={syncFullFile}
            onChange={(e) => setSyncFullFile(e.target.checked)}
            disabled={!status?.sessionFilesReady}
            className="mt-0.5 rounded"
          />
          Rebuild Historical Database from Uploaded File
        </label>

        {!status?.analysisInputsReady && (
          <p className="mb-3 text-xs text-quick-gray-light">
            Upload Blue Jay, Quick Logistics, and Primus, or ensure QuickBooks and Primus exist in
            PostgreSQL.
          </p>
        )}

        <p className="mb-3 text-xs text-quick-gray-light">{t("finance.analysisDurationHint")}</p>

        <button
          type="button"
          disabled={!status?.analysisInputsReady || running}
          onClick={handleAnalysis}
          className="rounded-lg bg-quick-yellow px-6 py-2 text-sm font-bold text-quick-black transition hover:bg-quick-yellow/90 disabled:opacity-40"
        >
          {running ? "Running Analysis…" : "Analysis"}
        </button>

        {(running || analysisResult || analysisError) && (
          <div className="mt-4">
            <FinanceAnalysisProgress running={running} result={analysisResult} error={analysisError} />
          </div>
        )}
      </section>

      {status?.lastPipeline && !running && (
        <section className="glass-card p-4">
          <h3 className="mb-2 text-sm font-semibold text-white">{t("finance.pipelineTitle")}</h3>
          <pre className="max-h-64 overflow-auto text-xs text-quick-gray-light">
            {JSON.stringify(status.lastPipeline, null, 2)}
          </pre>
        </section>
      )}

      <section>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-quick-yellow">
          {t("finance.databaseUpdates")}
        </h3>
        <div className="grid gap-4 md:grid-cols-3">
          <div className="glass-card p-4">
            <p className="mb-2 font-semibold text-white">Budget</p>
            <button
              type="button"
              onClick={() => downloadTemplate("budget", "budget_template.csv")}
              className="mb-3 inline-flex items-center gap-1 text-xs text-quick-yellow hover:underline"
            >
              <Download className="h-3 w-3" /> Template
            </button>
            <UploadSlot
              label="Budget file"
              accept=".csv,.xlsx,.xls"
              loaded={status?.budgetPending.loaded}
              rows={status?.budgetPending.rows}
              justLoadedRows={uploadedRows.budget ?? null}
              loading={uploading === "budget"}
              onUpload={(f) => handleUpload("budget", f)}
            />
            <button
              type="button"
              disabled={!status?.budgetPending.loaded || committing === "budget"}
              onClick={async () => {
                if (!isAuthenticated || committing) return;
                setCommitting("budget");
                setActionError(null);
                try {
                  const res = await apiCommitFinanceBudget();
                  await refreshStatus();
                  setActionSuccess(
                    `Budget database updated: ${(res.updated ?? 0).toLocaleString()} record(s).`,
                  );
                } catch (e) {
                  setActionError(e instanceof Error ? e.message : "Update failed");
                } finally {
                  setCommitting(null);
                }
              }}
              className="mt-3 w-full rounded-lg border border-quick-yellow/40 px-3 py-2 text-xs font-semibold text-quick-yellow disabled:opacity-40"
            >
              {committing === "budget" ? "Updating…" : "Update Budget Database"}
            </button>
          </div>

          <div className="glass-card p-4">
            <p className="mb-2 font-semibold text-white">Customers</p>
            <button
              type="button"
              onClick={() => downloadTemplate("customer", "customer_quickbooks_template.csv")}
              className="mb-3 inline-flex items-center gap-1 text-xs text-quick-yellow hover:underline"
            >
              <Download className="h-3 w-3" /> Template
            </button>
            <UploadSlot
              label="Customer file"
              accept=".csv,.xlsx,.xls"
              loaded={status?.customerPending.loaded}
              rows={status?.customerPending.rows}
              justLoadedRows={uploadedRows.customer ?? null}
              loading={uploading === "customer"}
              onUpload={(f) => handleUpload("customer", f)}
            />
            <button
              type="button"
              disabled={!status?.customerPending.loaded || committing === "customer"}
              onClick={async () => {
                if (!isAuthenticated || committing) return;
                setCommitting("customer");
                setActionError(null);
                try {
                  const res = await apiCommitFinanceCustomer();
                  await apiInvalidateFinanceCache();
                  await queryClient.invalidateQueries({ queryKey: ["finance"] });
                  await refreshStatus();
                  setActionSuccess(
                    `Customer database updated: ${(res.updated ?? 0).toLocaleString()} record(s).`,
                  );
                } catch (e) {
                  setActionError(e instanceof Error ? e.message : "Update failed");
                } finally {
                  setCommitting(null);
                }
              }}
              className="mt-3 w-full rounded-lg border border-quick-yellow/40 px-3 py-2 text-xs font-semibold text-quick-yellow disabled:opacity-40"
            >
              {committing === "customer" ? "Updating…" : "Update Customer Database"}
            </button>
          </div>

          <div className="glass-card p-4">
            <p className="mb-2 font-semibold text-white">New customers by BDM</p>
            <button
              type="button"
              onClick={() => downloadTemplate("newcustomer", "newcustomer_by_bdm_template.csv")}
              className="mb-3 inline-flex items-center gap-1 text-xs text-quick-yellow hover:underline"
            >
              <Download className="h-3 w-3" /> Template
            </button>
            <UploadSlot
              label="New customer file"
              accept=".csv,.xlsx,.xls"
              loaded={status?.newcustomerPending.loaded}
              rows={status?.newcustomerPending.rows}
              justLoadedRows={uploadedRows.newcustomer ?? null}
              loading={uploading === "newcustomer"}
              onUpload={(f) => handleUpload("newcustomer", f)}
            />
            <button
              type="button"
              disabled={!status?.newcustomerPending.loaded || committing === "newcustomer"}
              onClick={async () => {
                if (!isAuthenticated || committing) return;
                setCommitting("newcustomer");
                setActionError(null);
                try {
                  const res = await apiCommitFinanceNewCustomer();
                  await apiInvalidateFinanceCache();
                  await queryClient.invalidateQueries({ queryKey: ["finance"] });
                  await refreshStatus();
                  setActionSuccess(
                    `New customer database updated: ${(res.updated ?? 0).toLocaleString()} record(s).`,
                  );
                } catch (e) {
                  setActionError(e instanceof Error ? e.message : "Update failed");
                } finally {
                  setCommitting(null);
                }
              }}
              className="mt-3 w-full rounded-lg border border-quick-yellow/40 px-3 py-2 text-xs font-semibold text-quick-yellow disabled:opacity-40"
            >
              {committing === "newcustomer" ? "Updating…" : "Update New Customer Database"}
            </button>
          </div>
        </div>
      </section>

      <section className="glass-card p-4">
        <h3 className="mb-2 text-sm font-semibold text-white">{t("finance.qbAnalyticsRebuild")}</h3>
        <p className="mb-3 text-xs text-quick-gray-light">
          Rebuilds QuickBooks derived analytics from the current quickbooks table.
        </p>
        <button
          type="button"
          disabled={committing === "qb-analytics"}
          onClick={async () => {
            if (!isAuthenticated || committing) return;
            setCommitting("qb-analytics");
            setActionError(null);
            try {
              const res = await apiRefreshFinanceQbAnalytics();
              await apiInvalidateFinanceCache();
              await queryClient.invalidateQueries({ queryKey: ["finance"] });
              setActionSuccess(
                `Analytics rebuilt: ${res.counts.quickbooks_analytics?.toLocaleString() ?? 0} BL rows.`,
              );
            } catch (e) {
              setActionError(e instanceof Error ? e.message : "Rebuild failed");
            } finally {
              setCommitting(null);
            }
          }}
          className="rounded-lg border border-white/10 px-4 py-2 text-xs font-semibold text-white hover:bg-white/5 disabled:opacity-40"
        >
          {committing === "qb-analytics" ? "Rebuilding…" : "Refresh analytics from quickbooks"}
        </button>
      </section>
    </div>
  );
}

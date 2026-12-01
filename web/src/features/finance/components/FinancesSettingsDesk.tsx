"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Download, Loader2, Upload, Users, X } from "lucide-react";
import { AnalysisProgress } from "@/features/finance/components/AnalysisProgress";
import { CabinaSelect } from "@/features/finance/components/CabinaSelect";
import { PageHeader } from "@/shared/ui/page-header";
import { SectionTitle } from "@/shared/ui/section-title";
import {
  apiCloseFinanceMonth,
  apiCommitFinanceBudget,
  apiCommitFinanceNewCustomer,
  apiClearFinanceSystemFiles,
  apiDownloadFinanceTemplate,
  apiGetActiveJobs,
  apiGetFinanceMeta,
  apiGetFinanceUploadStatus,
  apiInvalidateFinanceCache,
  apiRefreshFinanceQbAnalytics,
  apiRefreshWarehousePallets,
  apiRunFinanceAnalysis,
  apiDownloadGeneralTariffTemplate,
  apiUploadFinanceFile,
  apiUploadGeneralTariff,
  jobErrorMessage,
  waitForJob,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceAnalysisResult, FinanceMeta, FinanceUploadStatus } from "@/types/finance";
import type { JobStatus } from "@/types/jobs";

type UploadSlotProps = {
  label: string;
  accept: string;
  disabled?: boolean;
  hint?: string;
  loaded?: boolean;
  rows?: number;
  onUpload: (file: File) => Promise<void>;
  loading?: boolean;
  loadingLabel?: string;
  justLoadedRows?: number | null;
};

const TARIFF_CLIENTS = ["Keramer", "Landers", "Salonin"] as const;

function GeneralTariffUpload() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [client, setClient] = useState<(typeof TARIFF_CLIENTS)[number]>("Keramer");
  const [uploading, setUploading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const onUpload = async (file: File) => {
    setUploading(true);
    setError(null);
    setMessage(null);
    try {
      const result = await apiUploadGeneralTariff(file, client);
      setMessage(
        t("finance.generalTariff.uploaded")
          .replace("{client}", result.client)
          .replace("{n}", String(result.rows)),
      );
      await queryClient.invalidateQueries({ queryKey: ["finance", "general-tariff"] });
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : t("finance.generalTariff.empty"));
    } finally {
      setUploading(false);
    }
  };

  const onDownload = async () => {
    setDownloading(true);
    setError(null);
    try {
      const blob = await apiDownloadGeneralTariffTemplate(client);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `tarifario_${client.toLowerCase()}.csv`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (downloadError) {
      setError(downloadError instanceof Error ? downloadError.message : t("finance.generalTariff.empty"));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
      <h3 className="text-sm font-semibold uppercase tracking-wide text-cabina-y-ink">
        {t("finance.generalTariff.uploadTitle")}
      </h3>
      <p className="mt-1 text-xs text-cabina-t2">{t("finance.generalTariff.uploadHint")}</p>
      <label className="mt-3 block max-w-xs text-xs text-cabina-t2">
        {t("finance.generalTariff.clientLabel")}
        <CabinaSelect
          ariaLabel={t("finance.generalTariff.clientLabel")}
          className="mt-1"
          value={client}
          onChange={(next) => setClient(next as (typeof TARIFF_CLIENTS)[number])}
          options={TARIFF_CLIENTS.map((name) => ({ value: name, label: name }))}
        />
      </label>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void onDownload()}
          disabled={downloading}
          className="inline-flex items-center gap-1 text-xs font-semibold text-cabina-y-ink hover:underline disabled:opacity-50"
        >
          {downloading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
          {t("finance.generalTariff.downloadTemplate")}
        </button>
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-cabina-b1 px-3 py-2 text-xs font-semibold transition hover:bg-cabina-s2">
          {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
          {t("finance.generalTariff.upload")}
          <input
            type="file"
            accept=".xlsx,.xls,.csv,.txt"
            className="hidden"
            disabled={uploading}
            onChange={async (event) => {
              const file = event.target.files?.[0];
              if (file) await onUpload(file);
              event.target.value = "";
            }}
          />
        </label>
      </div>
      {message ? <p className="mt-3 text-xs font-semibold text-cabina-pos">{message}</p> : null}
      {error ? <p className="mt-3 text-xs text-cabina-neg">{error}</p> : null}
    </section>
  );
}

function UploadSlot({
  label,
  accept,
  disabled,
  hint,
  loaded,
  rows,
  onUpload,
  loading,
  loadingLabel,
  justLoadedRows,
}: UploadSlotProps) {
  const showLoadedMessage = loading || justLoadedRows != null || loaded;
  const loadedCount = justLoadedRows ?? rows ?? 0;

  return (
    <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
      <p className="mb-2 text-sm font-semibold text-cabina-t1">{label}</p>
      {hint && <p className="mb-2 text-xs text-cabina-t2">{hint}</p>}

      {showLoadedMessage ? (
        <div className="flex min-h-[40px] items-center gap-2 rounded-lg border border-cabina-b1 bg-cabina-s2 px-3 py-2.5 text-xs">
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 shrink-0 animate-spin text-cabina-y-ink" />
              <span className="text-cabina-t2">{loadingLabel || "Uploading…"}</span>
            </>
          ) : (
            <span className="font-semibold text-cabina-pos">
              Loaded: {loadedCount.toLocaleString()} rows
            </span>
          )}
        </div>
      ) : (
        <label
          className={`inline-flex cursor-pointer items-center gap-2 rounded-lg border border-cabina-b1 px-3 py-2 text-xs font-semibold transition hover:bg-cabina-s2 ${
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
          className={`mt-2 inline-flex cursor-pointer items-center gap-2 rounded-lg border border-cabina-b1 px-3 py-2 text-xs font-semibold text-cabina-t2 transition hover:bg-cabina-s2 ${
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
    <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-cabina-s2"
      >
        <span className="text-sm font-semibold text-cabina-t1">{t("finance.summaryRules")}</span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>
      {open && (
        <div className="border-t border-cabina-b1 px-4 py-3 text-xs text-cabina-t2">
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
  const [uploadMessage, setUploadMessage] = useState<string>("");
  const [uploadedRows, setUploadedRows] = useState<Record<string, number>>({});
  const [running, setRunning] = useState(false);
  const [analysisMessage, setAnalysisMessage] = useState<string>("");
  const [analysisResult, setAnalysisResult] = useState<FinanceAnalysisResult | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [committing, setCommitting] = useState<
    "budget" | "customer" | "newcustomer" | "qb-analytics" | "warehouse-pallets" | null
  >(null);
  const [closeMonthOpen, setCloseMonthOpen] = useState(false);
  const [closingMonth, setClosingMonth] = useState(false);
  const uploadingRef = useRef<string | null>(null);
  const runningRef = useRef(false);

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
  const selectedPeriod = (meta?.periods ?? []).find((p) => p.year === year && p.month === month);
  const periodLabel = selectedPeriod?.label ?? `${month}/${year}`;
  const monthClosed = (meta?.closedMonths ?? []).some((p) => p.year === year && p.month === month);

  useEffect(() => {
    if (meta?.defaultPeriod) {
      setYear(meta.defaultPeriod.year);
      setMonth(meta.defaultPeriod.month);
    }
  }, [meta?.defaultPeriod]);

  const refreshStatus = useCallback(async () => {
    await queryClient.invalidateQueries({ queryKey: ["finance", "uploads"] });
  }, [queryClient]);

  const clearSystemFileLoaders = useCallback(() => {
    setUploadedRows((prev) => {
      const next = { ...prev };
      delete next.blue_jay;
      delete next.quick_logistics;
      delete next.primus;
      return next;
    });
  }, []);

  useEffect(() => {
    uploadingRef.current = uploading;
  }, [uploading]);

  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  useEffect(() => {
    return () => {
      if (uploadingRef.current || runningRef.current) return;
      clearSystemFileLoaders();
      void apiClearFinanceSystemFiles().catch(() => undefined);
    };
  }, [clearSystemFileLoaders]);

  const analysisFromJob = useCallback((job: JobStatus) => {
    const pipeline =
      job.progress?.pipeline ||
      (job.error && typeof job.error === "object" && job.error !== null && "pipeline" in job.error
        ? (job.error as { pipeline?: Record<string, unknown> }).pipeline
        : null) ||
      (job.result?.pipeline as Record<string, unknown> | undefined) ||
      null;
    setAnalysisMessage(job.progress?.message || (job.status === "queued" ? "Queued" : "Processing…"));
    if (pipeline) {
      setAnalysisResult({
        ok: job.status === "succeeded",
        insertedQuickbooks: Number(job.result?.insertedQuickbooks ?? 0),
        pipeline,
        log: Array.isArray(job.result?.log) ? (job.result?.log as string[]) : [],
        customerMissingCount: Number(job.result?.customerMissingCount ?? 0),
      });
    }
    if (job.status === "queued" || job.status === "running") {
      setRunning(true);
      setAnalysisError(null);
    } else if (job.status === "failed") {
      setRunning(false);
      setAnalysisError(jobErrorMessage(job.error));
    } else {
      setRunning(false);
    }
  }, []);

  const trackedJobs = useRef(new Set<string>());

  const followJob = useCallback(
    async (accepted: JobStatus) => {
      if (trackedJobs.current.has(accepted.id)) return accepted;
      trackedJobs.current.add(accepted.id);
      try {
      if (accepted.kind === "finance.upload" && accepted.uploadKind) {
        setUploading(accepted.uploadKind);
        setUploadMessage(accepted.progress?.message || "Queued");
      } else if (accepted.kind === "finance.analysis") {
        analysisFromJob(accepted);
      } else if (accepted.kind === "finance.commit_budget") {
        setCommitting("budget");
      } else if (accepted.kind === "finance.commit_customer") {
        setCommitting("customer");
      } else if (accepted.kind === "finance.commit_newcustomer") {
        setCommitting("newcustomer");
      } else if (accepted.kind === "finance.qb_refresh") {
        setCommitting("qb-analytics");
      } else if (accepted.kind === "finance.warehouse_pallets") {
        setCommitting("warehouse-pallets");
      }

      const job = await waitForJob(accepted.id, (update) => {
        if (update.kind === "finance.upload" && update.uploadKind) {
          setUploading(update.uploadKind);
          setUploadMessage(update.progress?.message || "Processing…");
        } else if (update.kind === "finance.analysis") {
          analysisFromJob(update);
        }
      });

      if (job.kind === "finance.upload") {
        setUploading(null);
        setUploadMessage("");
        if (job.status === "failed") {
          setActionError(jobErrorMessage(job.error));
          return job;
        }
        const rows = Number(job.result?.rows ?? 0);
        if (job.uploadKind) {
          setUploadedRows((prev) => ({ ...prev, [job.uploadKind as string]: rows }));
        }
        if (job.uploadKind === "warehouse_tariff") {
          setActionSuccess(
            `Warehouse tariff saved: ${rows.toLocaleString()} row(s).`,
          );
          await apiInvalidateFinanceCache();
          await queryClient.invalidateQueries({ queryKey: ["finance"] });
        }
        await refreshStatus();
        return job;
      }

      if (job.kind === "finance.analysis") {
        analysisFromJob(job);
        if (job.status === "succeeded") {
          clearSystemFileLoaders();
          await apiInvalidateFinanceCache();
          await queryClient.invalidateQueries({ queryKey: ["finance"] });
          await refreshStatus();
        }
        return job;
      }

      setCommitting(null);
      if (job.status === "failed") {
        setActionError(jobErrorMessage(job.error));
        return job;
      }
      if (job.kind === "finance.commit_budget") {
        setActionSuccess(
          `Budget database updated: ${Number(job.result?.updated ?? 0).toLocaleString()} record(s).`,
        );
      } else if (job.kind === "finance.commit_customer") {
        setActionSuccess(
          `Customer database updated: ${Number(job.result?.updated ?? 0).toLocaleString()} record(s).`,
        );
        await apiInvalidateFinanceCache();
        await queryClient.invalidateQueries({ queryKey: ["finance"] });
      } else if (job.kind === "finance.commit_newcustomer") {
        setActionSuccess(
          `New customer database updated: ${Number(job.result?.updated ?? 0).toLocaleString()} record(s).`,
        );
        await apiInvalidateFinanceCache();
        await queryClient.invalidateQueries({ queryKey: ["finance"] });
      } else if (job.kind === "finance.qb_refresh") {
        const counts = (job.result?.counts as Record<string, number> | undefined) || {};
        setActionSuccess(
          `Analytics rebuilt: ${Number(counts.quickbooks_analytics ?? 0).toLocaleString()} BL rows.`,
        );
        await apiInvalidateFinanceCache();
        await queryClient.invalidateQueries({ queryKey: ["finance"] });
      } else if (job.kind === "finance.warehouse_pallets") {
        const updated = Number(job.result?.updated ?? 0);
        const matched = Number(job.result?.matched ?? 0);
        const missing = Number(job.result?.missing ?? 0);
        const storage = (job.result?.storage as Record<string, unknown> | undefined) || {};
        const storageSaved = Number(storage.saved ?? 0);
        const year = Number(job.result?.year ?? 0);
        const month = Number(job.result?.month ?? 0);
        const period = year && month ? ` ${year}-${String(month).padStart(2, "0")}` : "";
        setActionSuccess(
          `PalletSizes recalculated${period}: ${updated.toLocaleString()} ASN rows (${matched.toLocaleString()} matched, ${missing.toLocaleString()} missing). Storage locations: ${storageSaved.toLocaleString()}.`,
        );
        await apiInvalidateFinanceCache();
        await queryClient.invalidateQueries({ queryKey: ["finance"] });
      }
      await refreshStatus();
      return job;
      } finally {
        trackedJobs.current.delete(accepted.id);
      }
    },
    [analysisFromJob, clearSystemFileLoaders, queryClient, refreshStatus],
  );

  useEffect(() => {
    if (!isAuthenticated || authLoading) return;
    let cancelled = false;
    void apiGetActiveJobs()
      .then((jobs) => {
        if (cancelled) return;
        jobs.forEach((job) => {
          void followJob(job);
        });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [authLoading, followJob, isAuthenticated]);

  const handleUpload = useCallback(
    async (kind: string, file: File) => {
      if (!isAuthenticated) return;
      setUploading(kind);
      setUploadMessage("Queued");
      setActionError(null);
      try {
        const accepted = await apiUploadFinanceFile(null, kind, file);
        await followJob(accepted);
      } catch (e) {
        setActionError(e instanceof Error ? e.message : "Upload failed");
        setUploading(null);
        setUploadMessage("");
      }
    },
    [followJob, isAuthenticated],
  );

  const handleAnalysis = useCallback(async () => {
    if (!isAuthenticated || !meta) return;
    const period = meta.periods.find((p) => p.year === year && p.month === month);
    setRunning(true);
    setAnalysisMessage("Queued");
    setAnalysisError(null);
    setAnalysisResult(null);
    setActionError(null);
    setActionSuccess(null);
    try {
      const accepted = await apiRunFinanceAnalysis(null, {
        year,
        month,
        periodLabel: period?.label ?? `${month}/${year}`,
        syncFullFile,
      });
      await followJob(accepted);
    } catch (e) {
      setRunning(false);
      setAnalysisError(e instanceof Error ? e.message : "Analysis failed");
    }
  }, [followJob, isAuthenticated, meta, month, syncFullFile, year]);

  const handleCloseMonth = useCallback(async () => {
    if (!isAuthenticated || closingMonth) return;
    setClosingMonth(true);
    setActionError(null);
    try {
      await apiCloseFinanceMonth(null, { year, month });
      await apiInvalidateFinanceCache();
      await queryClient.invalidateQueries({ queryKey: ["finance"] });
      setCloseMonthOpen(false);
      setActionSuccess(t("finance.closeMonthSuccess"));
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Close month failed");
    } finally {
      setClosingMonth(false);
    }
  }, [closingMonth, isAuthenticated, month, queryClient, t, year]);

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

  const bjOk = Boolean(status?.blueJay.loaded) || uploadedRows.blue_jay != null;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full space-y-6 bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("finance.settingsTitle")}
        subtitle={t("finance.settingsSubtitle")}
        actions={
          <Link
            href="/platform/finances/settings/customers"
            className="inline-flex h-8 items-center gap-2 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1 hover:bg-cabina-s2"
          >
            <Users className="h-3.5 w-3.5" />
            {t("finance.customerCatalog.openCatalog")}
          </Link>
        }
      />

      {actionError && (
        <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 whitespace-pre-wrap break-words border-cabina-neg/30 p-4 text-sm text-cabina-neg">
          {actionError}
        </div>
      )}
      {actionSuccess && (
        <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 border-cabina-pos/30 p-4 text-sm text-cabina-pos">{actionSuccess}</div>
      )}
      {(status?.messages?.length ?? 0) > 0 && (
        <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 text-sm text-cabina-t2">
          {status!.messages!.map((msg, index) => (
            <p key={`status-msg-${index}`}>{msg}</p>
          ))}
        </div>
      )}

      <section>
        <SectionTitle title={t("finance.systemFiles")} />
        <div className="grid gap-4 md:grid-cols-3">
          <UploadSlot
            label="Blue Jay Trucking"
            accept=".csv,.xlsx,.xls"
            loaded={status?.blueJay.loaded}
            rows={status?.blueJay.rows}
            justLoadedRows={uploadedRows.blue_jay ?? null}
            loading={uploading === "blue_jay"}
            loadingLabel={uploading === "blue_jay" ? uploadMessage : undefined}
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
            loadingLabel={uploading === "quick_logistics" ? uploadMessage : undefined}
            onUpload={(f) => handleUpload("quick_logistics", f)}
          />
          <UploadSlot
            label="Primus (optional)"
            accept=".csv,.xlsx,.xls,.txt"
            hint="Optional override. Daily API sync at 07:00 UTC (02:00 Colombia) feeds Finances and Brokerage."
            loaded={status?.primus.loaded}
            rows={status?.primus.rows}
            justLoadedRows={uploadedRows.primus ?? null}
            loading={uploading === "primus"}
            loadingLabel={uploading === "primus" ? uploadMessage : undefined}
            onUpload={(f) => handleUpload("primus", f)}
          />
        </div>
      </section>

      <GeneralTariffUpload />

      <RulesExpander />

      <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
        <SectionTitle title={t("finance.runAnalysis")} />
        <label className="mb-3 block text-xs text-cabina-t2">
          Analysis Month
          <CabinaSelect
            ariaLabel="Analysis Month"
            value={`${year}-${month}`}
            onChange={(next) => {
              const [y, m] = next.split("-").map(Number);
              setYear(y);
              setMonth(m);
            }}
            options={(meta?.periods ?? []).map((p) => ({
              value: `${p.year}-${p.month}`,
              label: p.label,
            }))}
            className="mt-1 w-full sm:max-w-md"
          />
        </label>

        <label className="mb-4 flex items-start gap-2 text-xs text-cabina-t2 sm:max-w-xl">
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
          <p className="mb-3 text-xs text-cabina-t2">
            Upload Blue Jay and Quick Logistics, or ensure QuickBooks exists in PostgreSQL. Primus
            is optional (API sync).
          </p>
        )}

        <p className="mb-3 text-xs text-cabina-t2">{t("finance.analysisDurationHint")}</p>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={!status?.analysisInputsReady || running}
            onClick={handleAnalysis}
            className="rounded-lg bg-cabina-y px-6 py-2 text-sm font-bold text-cabina-on-y transition hover:bg-cabina-y-hover disabled:opacity-40"
          >
            {running ? (analysisMessage === "Queued" ? "Queued…" : "Running Analysis…") : "Analysis"}
          </button>
          <button
            type="button"
            disabled={running || closingMonth}
            onClick={() => setCloseMonthOpen(true)}
            className="rounded-lg border border-cabina-y/40 px-6 py-2 text-sm font-semibold text-cabina-y-ink transition hover:bg-cabina-y-soft disabled:opacity-40"
          >
            {t("finance.closeMonth")}
          </button>
        </div>
        {monthClosed && (
          <p className="mt-2 text-xs text-cabina-pos">{t("finance.closeMonthAlreadyClosed")}</p>
        )}

        {(running || analysisResult || analysisError) && (
          <div className="mt-4">
            <AnalysisProgress
              running={running}
              result={analysisResult}
              error={analysisError}
              statusMessage={analysisMessage}
            />
          </div>
        )}
      </section>

      {status?.lastPipeline && !running && (
        <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
          <h3 className="mb-2 text-sm font-semibold text-cabina-t1">{t("finance.pipelineTitle")}</h3>
          <pre className="max-h-64 overflow-auto text-xs text-cabina-t2">
            {JSON.stringify(status.lastPipeline, null, 2)}
          </pre>
        </section>
      )}

      <section>
        <SectionTitle title={t("finance.databaseUpdates")} />
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
            <p className="mb-2 font-semibold text-cabina-t1">Budget</p>
            <button
              type="button"
              onClick={() => downloadTemplate("budget", "budget_template.csv")}
              className="mb-3 inline-flex items-center gap-1 text-xs text-cabina-y-ink hover:underline"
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
              loadingLabel={uploading === "budget" ? uploadMessage : undefined}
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
                  const accepted = await apiCommitFinanceBudget();
                  await followJob(accepted);
                } catch (e) {
                  setActionError(e instanceof Error ? e.message : "Update failed");
                  setCommitting(null);
                }
              }}
              className="mt-3 w-full rounded-lg border border-cabina-y/40 px-3 py-2 text-xs font-semibold text-cabina-y-ink disabled:opacity-40"
            >
              {committing === "budget" ? "Updating…" : "Update Budget Database"}
            </button>
          </div>

          <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
            <p className="mb-2 font-semibold text-cabina-t1">New customers by BDM</p>
            <button
              type="button"
              onClick={() => downloadTemplate("newcustomer", "newcustomer_by_bdm_template.csv")}
              className="mb-3 inline-flex items-center gap-1 text-xs text-cabina-y-ink hover:underline"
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
              loadingLabel={uploading === "newcustomer" ? uploadMessage : undefined}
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
                  const accepted = await apiCommitFinanceNewCustomer();
                  await followJob(accepted);
                } catch (e) {
                  setActionError(e instanceof Error ? e.message : "Update failed");
                  setCommitting(null);
                }
              }}
              className="mt-3 w-full rounded-lg border border-cabina-y/40 px-3 py-2 text-xs font-semibold text-cabina-y-ink disabled:opacity-40"
            >
              {committing === "newcustomer" ? "Updating…" : "Update New Customer Database"}
            </button>
          </div>
        </div>
      </section>

      <section>
        <SectionTitle title={t("finance.warehouseBilling")} />
        <p className="mb-4 text-xs text-cabina-t2">{t("finance.warehouseSettingsHint")}</p>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
            <p className="mb-2 font-semibold text-cabina-t1">{t("finance.warehouseTariff")}</p>
            <p className="mb-2 text-xs text-cabina-t2">{t("finance.warehouseTariffHint")}</p>
            <button
              type="button"
              onClick={() => downloadTemplate("warehouse_tariff", "warehouse_tariff_template.csv")}
              className="mb-3 inline-flex items-center gap-1 text-xs text-cabina-y-ink hover:underline"
            >
              <Download className="h-3 w-3" /> Template
            </button>
            <UploadSlot
              label={t("finance.warehouseTariffFile")}
              accept=".csv,.xlsx,.xls"
              loaded={status?.warehouseTariff?.loaded}
              rows={status?.warehouseTariff?.rows}
              justLoadedRows={uploadedRows.warehouse_tariff ?? null}
              loading={uploading === "warehouse_tariff"}
              loadingLabel={uploading === "warehouse_tariff" ? uploadMessage : undefined}
              onUpload={(f) => handleUpload("warehouse_tariff", f)}
            />
          </div>
          <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
            <p className="mb-2 font-semibold text-cabina-t1">{t("finance.warehousePalletsRefresh")}</p>
            <p className="mb-3 text-xs text-cabina-t2">{t("finance.warehousePalletsRefreshHint")}</p>
            <label className="mb-3 block text-xs text-cabina-t2">
              {t("finance.warehousePalletsRefreshMonth")}
              <CabinaSelect
                ariaLabel={t("finance.warehousePalletsRefreshMonth")}
                value={`${year}-${month}`}
                onChange={(next) => {
                  const [y, m] = next.split("-").map(Number);
                  setYear(y);
                  setMonth(m);
                }}
                options={(meta?.periods ?? []).map((p) => ({
                  value: `${p.year}-${p.month}`,
                  label: p.label,
                }))}
                className="mt-1 w-full"
              />
            </label>
            <button
              type="button"
              disabled={committing === "warehouse-pallets"}
              onClick={async () => {
                if (!isAuthenticated || committing) return;
                setCommitting("warehouse-pallets");
                setActionError(null);
                try {
                  const accepted = await apiRefreshWarehousePallets(null, { year, month });
                  await followJob(accepted);
                } catch (e) {
                  setActionError(e instanceof Error ? e.message : "Refresh failed");
                  setCommitting(null);
                }
              }}
              className="w-full rounded-lg border border-cabina-y/40 px-3 py-2 text-xs font-semibold text-cabina-y-ink disabled:opacity-40"
            >
              {committing === "warehouse-pallets"
                ? t("finance.warehousePalletsRefreshing")
                : t("finance.warehousePalletsRefreshAction")}
            </button>
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4">
        <h3 className="mb-2 text-sm font-semibold text-cabina-t1">{t("finance.qbAnalyticsRebuild")}</h3>
        <p className="mb-3 text-xs text-cabina-t2">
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
              const accepted = await apiRefreshFinanceQbAnalytics();
              await followJob(accepted);
            } catch (e) {
              setActionError(e instanceof Error ? e.message : "Rebuild failed");
              setCommitting(null);
            }
          }}
          className="rounded-lg border border-cabina-b1 px-4 py-2 text-xs font-semibold text-cabina-t1 hover:bg-cabina-s2 disabled:opacity-40"
        >
          {committing === "qb-analytics" ? "Rebuilding…" : "Refresh analytics from quickbooks"}
        </button>
      </section>

      {closeMonthOpen && (
        <div
          className="fixed inset-0 z-[80] flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="close-month-title"
        >
          <button
            type="button"
            className="absolute inset-0 bg-menu-scrim"
            aria-label={t("finance.closeMonthDismiss")}
            onClick={() => {
              if (!closingMonth) setCloseMonthOpen(false);
            }}
          />
          <div className="relative z-10 w-full max-w-md rounded-xl border border-cabina-b1 bg-cabina-s1 p-5 shadow-2xl">
            <div className="mb-4 flex items-start justify-between gap-3">
              <h3 id="close-month-title" className="font-plex text-lg font-bold text-cabina-t1">
                {t("finance.closeMonthTitle")}
              </h3>
              <button
                type="button"
                disabled={closingMonth}
                onClick={() => setCloseMonthOpen(false)}
                className="rounded-lg p-1 text-cabina-t2 transition hover:bg-cabina-s2 hover:text-cabina-t1 disabled:opacity-40"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-sm leading-relaxed text-cabina-t2">
              {t("finance.closeMonthBody").replace("{period}", periodLabel)}
            </p>
            <div className="mt-5 flex flex-wrap justify-end gap-2">
              <button
                type="button"
                disabled={closingMonth}
                onClick={() => setCloseMonthOpen(false)}
                className="rounded-lg border border-cabina-b1 px-4 py-2 text-sm font-semibold text-cabina-t1 transition hover:bg-cabina-s2 disabled:opacity-40"
              >
                {t("finance.closeMonthDismiss")}
              </button>
              <button
                type="button"
                disabled={closingMonth}
                onClick={() => void handleCloseMonth()}
                className="inline-flex items-center gap-2 rounded-lg bg-cabina-y px-4 py-2 text-sm font-bold text-cabina-on-y transition hover:bg-cabina-y-hover disabled:opacity-40"
              >
                {closingMonth && <Loader2 className="h-4 w-4 animate-spin" />}
                {t("finance.closeMonthConfirm")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

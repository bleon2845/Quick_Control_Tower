"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  apiDownloadRatesRunExport,
  apiDownloadRatesTemplate,
  apiGetRatesMeta,
  apiPreviewRatesFile,
  apiValidateFedEx,
  ratesQuoteImmediateStream,
  ratesReplaceMasterStream,
  ratesWeeklyQuoteStream,
} from "@/features/rates/api";
import { downloadBlob, formatCount, isConnectionError } from "@/features/rates/model/format";
import type {
  CarrierFilter,
  RatesImmediateComplete,
  RatesPreviewResult,
  RatesProgressEvent,
  RatesSseHandler,
} from "@/types/rates";

export type RatesConfirm = "master" | "immediate" | "weekly" | null;
export type RatesBusy = Exclude<RatesConfirm, null> | null;

export function useRatesDesk() {
  const { t, locale } = useTranslation();
  const { isAuthenticated } = useAuth();
  const queryClient = useQueryClient();
  const metaQuery = useQuery({
    queryKey: ["rates-meta"],
    queryFn: () => apiGetRatesMeta(),
    enabled: isAuthenticated,
  });

  const [carrierFilter, setCarrierFilter] = useState<CarrierFilter>("Todos");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<RatesPreviewResult | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [templateError, setTemplateError] = useState<string | null>(null);
  const [progress, setProgress] = useState<RatesProgressEvent | null>(null);
  const [busy, setBusy] = useState<RatesBusy>(null);
  const [errorOwner, setErrorOwner] = useState<RatesBusy>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [masterMessage, setMasterMessage] = useState<string | null>(null);
  const [weeklyMessage, setWeeklyMessage] = useState<string | null>(null);
  const [immediateResult, setImmediateResult] = useState<RatesImmediateComplete | null>(null);
  const [fedexLoading, setFedexLoading] = useState(false);
  const [fedexMessage, setFedexMessage] = useState<string | null>(null);
  const [fedexError, setFedexError] = useState<string | null>(null);
  const [exportingId, setExportingId] = useState<number | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<RatesConfirm>(null);

  const invalidateMeta = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["rates-meta"] });
  }, [queryClient]);

  const handleTemplateDownload = useCallback(async () => {
    if (!isAuthenticated) return;
    setTemplateError(null);
    try {
      const blob = await apiDownloadRatesTemplate();
      downloadBlob(blob, "easypost_rates_plantilla.xlsx");
    } catch (error) {
      setTemplateError(error instanceof Error ? error.message : t("rates.templateFailed"));
    }
  }, [isAuthenticated, t]);

  const handleFileChange = useCallback(
    async (file: File | null) => {
      setSelectedFile(file);
      setPreview(null);
      setPreviewError(null);
      setImmediateResult(null);
      setActionError(null);
      setMasterMessage(null);
      if (!file || !isAuthenticated) return;
      setPreviewLoading(true);
      try {
        setPreview(await apiPreviewRatesFile(null, file));
      } catch (error) {
        setPreviewError(error instanceof Error ? error.message : t("rates.previewFailed"));
      } finally {
        setPreviewLoading(false);
      }
    },
    [isAuthenticated, t],
  );

  const runStream = useCallback(
    async (kind: Exclude<RatesBusy, null>, runner: (onEvent: RatesSseHandler) => Promise<void>, onComplete?: (data: unknown) => void) => {
      if (!isAuthenticated || busy) return;
      setBusy(kind);
      setErrorOwner(kind);
      setActionError(null);
      setProgress(null);
      let finished = false;
      try {
        await runner((event, data) => {
          if (event === "progress") setProgress(data as RatesProgressEvent);
          if (event === "error") {
            finished = true;
            setActionError((data as { message?: string }).message ?? t("rates.actionFailed"));
          }
          if (event === "complete") {
            finished = true;
            onComplete?.(data);
            invalidateMeta();
          }
        });
        if (!finished) setActionError(t("rates.connectionLost"));
      } catch (error) {
        setActionError(isConnectionError(error) ? t("rates.connectionLost") : error instanceof Error ? error.message : t("rates.actionFailed"));
      } finally {
        setBusy(null);
        setProgress(null);
      }
    },
    [busy, invalidateMeta, isAuthenticated, t],
  );

  const confirmAction = useCallback(async () => {
    const kind = confirm;
    setConfirm(null);
    if (kind === "master" && selectedFile) {
      setMasterMessage(null);
      setImmediateResult(null);
      await runStream("master", (onEvent) => ratesReplaceMasterStream(null, selectedFile, onEvent), () => {
        setMasterMessage(t("rates.masterUpdated"));
      });
    }
    if (kind === "immediate" && selectedFile) {
      setImmediateResult(null);
      await runStream(
        "immediate",
        (onEvent) => ratesQuoteImmediateStream(null, selectedFile, carrierFilter, onEvent),
        (data) => setImmediateResult(data as RatesImmediateComplete),
      );
    }
    if (kind === "weekly") {
      setWeeklyMessage(null);
      await runStream("weekly", (onEvent) => ratesWeeklyQuoteStream(null, carrierFilter, onEvent), (data) => {
        const result = data as { runId: number; inputRowCount: number; quoteRowCount: number };
        setWeeklyMessage(
          `${t("rates.weeklySuccess")} #${result.runId}: ${formatCount(result.inputRowCount, locale)} ${t("rates.entries")}, ${formatCount(result.quoteRowCount, locale)} ${t("rates.quoteRows")}.`,
        );
      });
    }
  }, [carrierFilter, confirm, locale, runStream, selectedFile, t]);

  const handleFedexValidate = useCallback(async () => {
    if (!isAuthenticated || fedexLoading) return;
    setFedexLoading(true);
    setFedexMessage(null);
    setFedexError(null);
    try {
      const result = await apiValidateFedEx();
      setFedexMessage(result.status === "FOUND" ? t("rates.fedexFound") : t("rates.fedexNotFound"));
    } catch (error) {
      setFedexError(error instanceof Error ? error.message : t("rates.actionFailed"));
    } finally {
      setFedexLoading(false);
    }
  }, [fedexLoading, isAuthenticated, t]);

  const exportRun = useCallback(
    async (runId: number, filename: string) => {
      if (!isAuthenticated || exportingId != null) return;
      setExportingId(runId);
      setExportError(null);
      try {
        const blob = await apiDownloadRatesRunExport(null, runId);
        downloadBlob(blob, filename);
      } catch (error) {
        setExportError(error instanceof Error ? error.message : t("rates.exportFailed"));
      } finally {
        setExportingId(null);
      }
    },
    [exportingId, isAuthenticated, t],
  );

  return {
    metaQuery,
    carrierFilter,
    setCarrierFilter,
    selectedFile,
    preview,
    previewLoading,
    previewError,
    templateError,
    progress,
    busy,
    errorOwner,
    actionError,
    masterMessage,
    weeklyMessage,
    immediateResult,
    fedexLoading,
    fedexMessage,
    fedexError,
    exportingId,
    exportError,
    confirm,
    setConfirm,
    handleTemplateDownload,
    handleFileChange,
    confirmAction,
    handleFedexValidate,
    exportRun,
  };
}

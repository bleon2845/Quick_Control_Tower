"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Loader2, Pencil, Trash2, Upload } from "lucide-react";
import { todayIsoDate } from "@/components/kpi/DatePickerField";
import OnTimeClaimForm, {
  ON_TIME_RESPONSIBLE_OPTIONS,
  ON_TIME_STATUS_OPTIONS,
  onTimeTypeOptions,
} from "@/components/kpi/OnTimeClaimForm";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  apiCreateKpiOnTime,
  apiDeleteKpiOnTime,
  apiDownloadKpiOnTimeTemplate,
  apiGetInboundMeta,
  apiListKpiOnTime,
  apiPatchKpiOnTimeBulk,
  apiUploadKpiOnTimeExcel,
} from "@/lib/api";
import type { OnTimeNovedad, OnTimeNovedadPayload, OnTimeStream } from "@/types/kpi-on-time";

type OnTimeSettingsSectionProps = {
  stream: OnTimeStream;
};

function emptyForm(stream: OnTimeStream): OnTimeNovedadPayload {
  return {
    customer: "",
    reportDate: todayIsoDate(),
    resolutionDate: null,
    orderNumber: "",
    type: onTimeTypeOptions(stream)[0],
    responsible: "Quick",
    status: ON_TIME_STATUS_OPTIONS[0],
    comments: "",
  };
}

function formatCell(value: string | number | null | undefined): string {
  if (value == null || value === "") return "—";
  return String(value);
}

function novedadToForm(row: OnTimeNovedad, stream: OnTimeStream): OnTimeNovedadPayload {
  return {
    customer: row.customer,
    reportDate: row.reportDate,
    resolutionDate: row.resolutionDate,
    orderNumber: row.orderNumber,
    type: row.type || onTimeTypeOptions(stream)[0],
    responsible: row.responsible || "Quick",
    status: row.status || ON_TIME_STATUS_OPTIONS[0],
    comments: row.comments,
  };
}

export default function OnTimeSettingsSection({ stream }: OnTimeSettingsSectionProps) {
  const { user } = useAuth();
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const typeOptions = onTimeTypeOptions(stream);

  const [form, setForm] = useState<OnTimeNovedadPayload>(() => emptyForm(stream));
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [uploading, setUploading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [selectedKeys, setSelectedKeys] = useState<Set<string>>(new Set());
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [bulkStatus, setBulkStatus] = useState("");
  const [bulkType, setBulkType] = useState("");
  const [bulkResponsible, setBulkResponsible] = useState("");
  const formAnchorRef = useRef<HTMLDivElement>(null);
  const selectAllRef = useRef<HTMLInputElement>(null);

  const canDelete = user?.profile?.name === "company_admin";
  const eventFieldKey =
    stream === "inbound" ? t("kpi.onTime.fields.bookedInDate") : t("kpi.onTime.fields.despatchDate");
  const orderFieldKey =
    stream === "inbound" ? t("kpi.onTime.fields.asn") : t("kpi.onTime.fields.order");
  const templateName = `kpi_on_time_${stream}_plantilla.xlsx`;
  const csvName = `kpi-on-time-${stream}.csv`;

  const resetForm = useCallback(() => {
    setForm(emptyForm(stream));
    setEditingKey(null);
  }, [stream]);

  useEffect(() => {
    setForm(emptyForm(stream));
    setSearchInput("");
    setSearch("");
    setFeedback(null);
    setSelectedKeys(new Set());
    setEditingKey(null);
    setBulkStatus("");
    setBulkType("");
    setBulkResponsible("");
  }, [stream]);

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchInput.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const listQuery = useQuery({
    queryKey: ["kpi-on-time", stream, search],
    queryFn: () => apiListKpiOnTime(null, stream, { limit: 500, q: search }),
  });

  const metaQuery = useQuery({
    queryKey: ["kpi-on-time", "inbound-meta"],
    queryFn: () => apiGetInboundMeta(),
  });

  const clients = useMemo(
    () => (metaQuery.data?.clients ?? []).filter((client) => client && client !== "All"),
    [metaQuery.data?.clients],
  );

  const createMutation = useMutation({
    mutationFn: (payload: OnTimeNovedadPayload) => apiCreateKpiOnTime(null, stream, payload),
    onSuccess: (result) => {
      const action = result.updated ? t("kpi.onTime.updatedOne") : t("kpi.onTime.insertedOne");
      setFeedback({ type: "success", text: action });
      resetForm();
      void queryClient.invalidateQueries({ queryKey: ["kpi-on-time", stream] });
    },
    onError: (error: unknown) => {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.onTime.saveError"),
      });
    },
  });

  const onUpload = useCallback(
    async (file: File) => {
      setUploading(true);
      setFeedback(null);
      try {
        const result = await apiUploadKpiOnTimeExcel(null, stream, file);
        const parts = [
          t("kpi.onTime.uploadResult")
            .replace("{inserted}", String(result.inserted))
            .replace("{updated}", String(result.updated)),
        ];
        if (result.skipped) {
          parts.push(t("kpi.onTime.uploadSkipped").replace("{skipped}", String(result.skipped)));
        }
        setFeedback({ type: "success", text: parts.join(" ") });
        void queryClient.invalidateQueries({ queryKey: ["kpi-on-time", stream] });
      } catch (error: unknown) {
        setFeedback({
          type: "error",
          text: error instanceof Error ? error.message : t("kpi.onTime.uploadError"),
        });
      } finally {
        setUploading(false);
      }
    },
    [queryClient, stream, t],
  );

  const onDownloadTemplate = useCallback(async () => {
    setDownloading(true);
    try {
      const blob = await apiDownloadKpiOnTimeTemplate(null, stream);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = templateName;
      link.click();
      URL.revokeObjectURL(url);
    } catch (error: unknown) {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.onTime.templateError"),
      });
    } finally {
      setDownloading(false);
    }
  }, [stream, t, templateName]);

  const onSubmit = () => {
    setFeedback(null);
    if (!form.orderNumber.trim()) {
      setFeedback({ type: "error", text: t("kpi.onTime.orderRequired") });
      return;
    }
    createMutation.mutate({
      ...form,
      customer: form.customer.trim(),
      orderNumber: form.orderNumber.trim(),
      type: form.type.trim(),
      responsible: form.responsible.trim(),
      status: form.status.trim(),
      comments: form.comments.trim(),
    });
  };

  const rows = listQuery.data?.rows ?? [];
  const total = listQuery.data?.total ?? 0;
  const visibleKeys = useMemo(() => rows.map((row) => row.orderNumber), [rows]);
  const allVisibleSelected = visibleKeys.length > 0 && visibleKeys.every((key) => selectedKeys.has(key));
  const someVisibleSelected = visibleKeys.some((key) => selectedKeys.has(key));

  useEffect(() => {
    if (!selectAllRef.current) return;
    selectAllRef.current.indeterminate = someVisibleSelected && !allVisibleSelected;
  }, [allVisibleSelected, someVisibleSelected]);

  const loadRowForEdit = useCallback(
    (row: OnTimeNovedad) => {
      setForm(novedadToForm(row, stream));
      setEditingKey(row.orderNumber);
      setFeedback(null);
      window.requestAnimationFrame(() => {
        formAnchorRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    },
    [stream],
  );

  const toggleRow = (key: string) => {
    setSelectedKeys((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const toggleAllVisible = () => {
    setSelectedKeys((current) => {
      if (allVisibleSelected) {
        const next = new Set(current);
        visibleKeys.forEach((key) => next.delete(key));
        return next;
      }
      return new Set([...current, ...visibleKeys]);
    });
  };

  const selectedRows = useMemo(
    () => rows.filter((row) => selectedKeys.has(row.orderNumber)),
    [rows, selectedKeys],
  );

  const bulkMutation = useMutation({
    mutationFn: () => {
      const patch: {
        keys: string[];
        status?: string;
        type?: string;
        responsible?: string;
      } = {
        keys: selectedRows.map((row) => row.orderNumber),
      };
      if (bulkStatus) patch.status = bulkStatus;
      if (bulkType) patch.type = bulkType;
      if (bulkResponsible) patch.responsible = bulkResponsible;
      if (!patch.status && !patch.type && !patch.responsible) {
        throw new Error(t("kpi.onTime.bulkNeedField"));
      }
      return apiPatchKpiOnTimeBulk(null, stream, patch);
    },
    onSuccess: (result) => {
      setFeedback({
        type: "success",
        text: t("kpi.onTime.bulkUpdated").replace("{n}", String(result.updated)),
      });
      setSelectedKeys(new Set());
      setBulkStatus("");
      setBulkType("");
      setBulkResponsible("");
      void queryClient.invalidateQueries({ queryKey: ["kpi-on-time", stream] });
    },
    onError: (error: unknown) => {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.onTime.saveError"),
      });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (keys: string[]) => apiDeleteKpiOnTime(null, stream, keys),
    onSuccess: (result, keys) => {
      setFeedback({
        type: "success",
        text: t("kpi.onTime.deletedCount").replace("{n}", String(result.deleted)),
      });
      setSelectedKeys(new Set());
      if (editingKey && keys.includes(editingKey)) {
        resetForm();
      }
      void queryClient.invalidateQueries({ queryKey: ["kpi-on-time", stream] });
    },
    onError: (error: unknown) => {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.onTime.deleteError"),
      });
    },
  });

  const requestDelete = useCallback(
    (keys: string[]) => {
      if (!canDelete || keys.length === 0 || deleteMutation.isPending) return;
      const message =
        keys.length === 1
          ? t("kpi.onTime.deleteConfirmOne")
          : t("kpi.onTime.deleteConfirmMany").replace("{n}", String(keys.length));
      if (!window.confirm(message)) return;
      deleteMutation.mutate(keys);
    },
    [canDelete, deleteMutation, t],
  );

  const exportRows = useMemo(
    () =>
      rows.map((row: OnTimeNovedad) => ({
        CUSTOMER: row.customer,
        "REPORT DATE": row.reportDate ?? "",
        "ORDER DATE": row.orderDate ?? "",
        [eventFieldKey]: row.eventDate ?? "",
        "RESOLUTION DATE": row.resolutionDate ?? "",
        [orderFieldKey]: row.orderNumber,
        TYPE: row.type,
        RESPONSIBLE: row.responsible,
        STATUS: row.status,
        COMMENTS: row.comments,
        SOURCE: row.source,
      })),
    [eventFieldKey, orderFieldKey, rows],
  );

  const exportColumns = useMemo(
    () => [
      "CUSTOMER",
      "REPORT DATE",
      "ORDER DATE",
      eventFieldKey,
      "RESOLUTION DATE",
      orderFieldKey,
      "TYPE",
      "RESPONSIBLE",
      "STATUS",
      "COMMENTS",
      "SOURCE",
    ],
    [eventFieldKey, orderFieldKey],
  );

  return (
    <section className="space-y-6">
      <div className="inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
        {stream === "inbound" ? t("kpi.onTime.badgeInbound") : t("kpi.onTime.badgeOutbound")}
      </div>

      {feedback && (
        <div
          className={`rounded-lg border px-4 py-3 text-sm ${
            feedback.type === "success"
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
              : "border-red-500/30 bg-red-500/10 text-red-300"
          }`}
        >
          {feedback.text}
        </div>
      )}

      <div className="glass-card space-y-4 p-5">
        <div>
          <h2 className="font-serif text-[20px] font-normal text-ledger-ink">
            {t("kpi.onTime.uploadTitle")}
          </h2>
          <p className="mt-1 text-xs text-quick-gray-light">
            {stream === "inbound" ? t("kpi.onTime.uploadHintInbound") : t("kpi.onTime.uploadHintOutbound")}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={onDownloadTemplate}
            disabled={downloading}
            className="inline-flex items-center gap-2 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-2 text-xs font-semibold text-quick-yellow transition hover:bg-quick-yellow/10 disabled:opacity-50"
          >
            {downloading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
            {t("kpi.onTime.downloadTemplate")}
          </button>
          <label
            className={`inline-flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs font-semibold text-white transition hover:bg-white/5 ${
              uploading ? "pointer-events-none opacity-40" : ""
            }`}
          >
            {uploading ? <Loader2 className="h-4 w-4 animate-spin text-ledger-ink" /> : <Upload className="h-4 w-4" />}
            {uploading ? t("kpi.onTime.uploading") : t("kpi.onTime.chooseFile")}
            <input
              type="file"
              accept=".xlsx,.xls,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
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
        <p className="text-[11px] uppercase tracking-wide text-quick-gray-light">
          {t("kpi.onTime.columnsLabel")}: CUSTOMER, REPORT DATE, RESOLUTION DATE,{" "}
          {stream === "inbound" ? "ASN ID" : "ORDER"}, TYPE, RESPONSIBLE, STATUS, COMMENTS
        </p>
      </div>

      <div ref={formAnchorRef}>
        <h2 className="font-display text-sm font-bold uppercase tracking-[0.18em] text-quick-yellow">
          {t("kpi.onTime.claimTitle")}
        </h2>
        <p className="mb-4 mt-1 text-sm text-quick-gray-light">{t("kpi.onTime.claimSubtitle")}</p>
        <OnTimeClaimForm
          stream={stream}
          form={form}
          clients={clients}
          submitting={createMutation.isPending}
          editing={Boolean(editingKey)}
          onFormChange={setForm}
          onSubmit={onSubmit}
          onCancel={resetForm}
        />
      </div>

      <div className="glass-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/5 p-4">
          <div>
            <h2 className="font-serif text-[20px] font-normal text-ledger-ink">
              {t("kpi.onTime.listTitle")}
            </h2>
            <p className="text-xs text-quick-gray-light">
              {t("kpi.onTime.listCount")
                .replace("{shown}", String(rows.length))
                .replace("{total}", String(total))}
            </p>
            <p className="mt-1 text-[11px] text-quick-gray-light">{t("kpi.onTime.bulkHint")}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              className="w-56 rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-1.5 text-xs text-ledger-ink outline-none focus:border-ledger-ink"
              placeholder={t("kpi.onTime.search")}
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
            <TableCsvExportButton
              rows={exportRows}
              columns={exportColumns}
              totalRows={total}
              downloadFilename={csvName}
            />
          </div>
        </div>

        {listQuery.isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-8 w-8 animate-spin text-ledger-ink" />
          </div>
        ) : rows.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-quick-gray-light">{t("kpi.onTime.emptyList")}</p>
        ) : (
          <>
            {selectedRows.length > 0 && (
              <div className="flex flex-wrap items-end gap-3 border-b border-white/5 bg-quick-yellow/5 px-4 py-3">
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-quick-yellow">
                  {t("kpi.onTime.selectedCount").replace("{n}", String(selectedRows.length))}
                </p>
                <label className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
                  {t("kpi.onTime.labels.status")}
                  <select
                    className="mt-1 block rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1.5 text-xs text-ledger-ink"
                    value={bulkStatus}
                    onChange={(event) => setBulkStatus(event.target.value)}
                  >
                    <option value="">—</option>
                    {ON_TIME_STATUS_OPTIONS.map((status) => (
                      <option key={status} value={status}>
                        {t(`kpi.onTime.status.${status.toLowerCase()}`)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
                  {t("kpi.onTime.labels.type")}
                  <select
                    className="mt-1 block rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1.5 text-xs text-ledger-ink"
                    value={bulkType}
                    onChange={(event) => setBulkType(event.target.value)}
                  >
                    <option value="">—</option>
                    {typeOptions.map((type) => (
                      <option key={type} value={type}>
                        {type}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
                  {t("kpi.onTime.labels.responsible")}
                  <select
                    className="mt-1 block rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1.5 text-xs text-ledger-ink"
                    value={bulkResponsible}
                    onChange={(event) => setBulkResponsible(event.target.value)}
                  >
                    <option value="">—</option>
                    {ON_TIME_RESPONSIBLE_OPTIONS.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  type="button"
                  disabled={bulkMutation.isPending}
                  onClick={() => bulkMutation.mutate()}
                  className="btn-primary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs disabled:opacity-50"
                >
                  {bulkMutation.isPending ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    t("kpi.onTime.applySelected")
                  )}
                </button>
                {selectedRows.length === 1 && (
                  <button
                    type="button"
                    onClick={() => loadRowForEdit(selectedRows[0])}
                    className="inline-flex items-center gap-1 rounded-lg border border-quick-yellow/30 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:bg-quick-yellow/10"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    {t("kpi.onTime.editSelected")}
                  </button>
                )}
                {canDelete && (
                  <button
                    type="button"
                    disabled={deleteMutation.isPending}
                    onClick={() => requestDelete(selectedRows.map((row) => row.orderNumber))}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-red-400/40 bg-red-500/10 px-3 py-1.5 text-xs font-semibold text-red-300 transition hover:bg-red-500/20 disabled:opacity-50"
                  >
                    {deleteMutation.isPending ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Trash2 className="h-3.5 w-3.5" />
                    )}
                    {t("kpi.onTime.deleteSelected")}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setSelectedKeys(new Set())}
                  className="rounded-lg border border-white/15 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-white/5"
                >
                  {t("kpi.onTime.clearSelection")}
                </button>
              </div>
            )}
            <div className="max-h-[420px] overflow-auto">
              <table className="min-w-full text-left font-[Inter] text-[0.75rem]">
                <thead className="sticky top-0 bg-[#111111]">
                  <tr className="text-[10px] font-bold uppercase tracking-wide text-quick-yellow">
                    <th className="px-3 py-3">
                      <input
                        ref={selectAllRef}
                        type="checkbox"
                        className="h-4 w-4 cursor-pointer accent-[#FDD402]"
                        checked={allVisibleSelected}
                        onChange={toggleAllVisible}
                        aria-label={t("kpi.onTime.selectAll")}
                      />
                    </th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.customer")}</th>
                    <th className="px-3 py-3">{orderFieldKey}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.type")}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.status")}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.responsible")}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.reportDate")}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.orderDate")}</th>
                    <th className="px-3 py-3">{eventFieldKey}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.resolutionDate")}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.comments")}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.fields.source")}</th>
                    <th className="px-3 py-3">{t("kpi.onTime.actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => {
                    const key = row.orderNumber;
                    const selected = selectedKeys.has(key);
                    const editing = editingKey === key;
                    return (
                      <tr
                        key={key}
                        className={`border-t border-white/5 text-white ${
                          selected || editing ? "bg-quick-yellow/10" : ""
                        }`}
                      >
                        <td className="px-3 py-2.5">
                          <input
                            type="checkbox"
                            className="h-4 w-4 cursor-pointer accent-[#FDD402]"
                            checked={selected}
                            onChange={() => toggleRow(key)}
                            aria-label={`${orderFieldKey} ${row.orderNumber}`}
                          />
                        </td>
                        <td className="px-3 py-2.5">{formatCell(row.customer)}</td>
                        <td className="px-3 py-2.5 font-medium">{formatCell(row.orderNumber)}</td>
                        <td className="px-3 py-2.5">{formatCell(row.type)}</td>
                        <td className="px-3 py-2.5">{formatCell(row.status)}</td>
                        <td className="px-3 py-2.5">{formatCell(row.responsible)}</td>
                        <td className="px-3 py-2.5">{formatCell(row.reportDate)}</td>
                        <td className="px-3 py-2.5">{formatCell(row.orderDate)}</td>
                        <td className="px-3 py-2.5">{formatCell(row.eventDate)}</td>
                        <td className="px-3 py-2.5">{formatCell(row.resolutionDate)}</td>
                        <td className="max-w-[220px] truncate px-3 py-2.5 text-quick-gray-light" title={row.comments}>
                          {formatCell(row.comments)}
                        </td>
                        <td className="px-3 py-2.5 uppercase text-quick-gray-light">{formatCell(row.source)}</td>
                        <td className="px-3 py-2.5">
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => loadRowForEdit(row)}
                              className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-2 py-1 text-[11px] font-semibold text-quick-yellow transition hover:border-quick-yellow/40 hover:bg-quick-yellow/10"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                              {t("kpi.onTime.edit")}
                            </button>
                            {canDelete && (
                              <button
                                type="button"
                                disabled={deleteMutation.isPending}
                                onClick={() => requestDelete([row.orderNumber])}
                                className="inline-flex items-center gap-1 rounded-lg border border-red-400/30 px-2 py-1 text-[11px] font-semibold text-red-300 transition hover:bg-red-500/15 disabled:opacity-50"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                                {t("kpi.onTime.delete")}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

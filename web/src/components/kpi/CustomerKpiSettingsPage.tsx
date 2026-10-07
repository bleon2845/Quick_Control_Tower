"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Loader2, Pencil, Trash2, Upload } from "lucide-react";
import InFullClaimForm, {
  IN_FULL_RESPONSIBLE_OPTIONS,
  IN_FULL_STATUS_OPTIONS,
  IN_FULL_TYPE_OPTIONS,
} from "@/components/kpi/InFullClaimForm";
import { todayIsoDate } from "@/components/kpi/DatePickerField";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import KpiModuleFrame from "@/components/platform/KpiModuleFrame";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  apiCreateKpiInFull,
  apiDeleteKpiInFull,
  apiDownloadKpiInFullTemplate,
  apiGetInboundMeta,
  apiListKpiInFull,
  apiPatchKpiInFullBulk,
  apiUploadKpiInFullExcel,
} from "@/lib/api";
import type { InFullNovedad, InFullNovedadPayload } from "@/types/kpi-in-full";

function emptyForm(): InFullNovedadPayload {
  return {
    customer: "",
    reportDate: todayIsoDate(),
    orderDate: null,
    resolutionDate: null,
    orderNumber: "",
    type: IN_FULL_TYPE_OPTIONS[0],
    responsible: "Quick",
    sku: "",
    qty: 0,
    cost: null,
    status: IN_FULL_STATUS_OPTIONS[0],
    comments: "",
  };
}

function parseOptionalNumber(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed.replace(",", "."));
  return Number.isFinite(parsed) ? parsed : null;
}

function formatCell(value: string | number | null | undefined): string {
  if (value == null || value === "") return "—";
  return String(value);
}

function rowKey(row: { orderNumber: string; sku: string }): string {
  return `${row.orderNumber}::${row.sku}`;
}

function novedadToForm(row: InFullNovedad): InFullNovedadPayload {
  return {
    customer: row.customer,
    reportDate: row.reportDate,
    orderDate: row.orderDate,
    resolutionDate: row.resolutionDate,
    orderNumber: row.orderNumber,
    type: row.type || IN_FULL_TYPE_OPTIONS[0],
    responsible: row.responsible || "Quick",
    sku: row.sku,
    qty: row.qty,
    cost: row.cost,
    status: row.status || IN_FULL_STATUS_OPTIONS[0],
    comments: row.comments,
  };
}

export default function CustomerKpiSettingsPage() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [form, setForm] = useState<InFullNovedadPayload>(emptyForm);
  const [qtyInput, setQtyInput] = useState("0");
  const [costInput, setCostInput] = useState("");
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

  const isCompany = user?.userType === "company";
  const canDelete = user?.profile?.name === "company_admin";

  const resetForm = useCallback(() => {
    setForm(emptyForm());
    setQtyInput("0");
    setCostInput("");
    setEditingKey(null);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchInput.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    if (!authLoading && user && !isCompany) {
      router.replace("/platform/customer-kpi/inbound");
    }
  }, [authLoading, isCompany, router, user]);

  const listQuery = useQuery({
    queryKey: ["kpi-in-full", search],
    enabled: isAuthenticated && !authLoading && isCompany,
    queryFn: () => apiListKpiInFull(null, { limit: 500, q: search }),
  });

  const metaQuery = useQuery({
    queryKey: ["kpi-in-full", "inbound-meta"],
    enabled: isAuthenticated && !authLoading && isCompany,
    queryFn: () => apiGetInboundMeta(),
  });

  const clients = useMemo(
    () => (metaQuery.data?.clients ?? []).filter((client) => client && client !== "All"),
    [metaQuery.data?.clients],
  );

  const createMutation = useMutation({
    mutationFn: (payload: InFullNovedadPayload) => apiCreateKpiInFull(null, payload),
    onSuccess: (result) => {
      const action = result.updated ? t("kpi.inFull.updatedOne") : t("kpi.inFull.insertedOne");
      setFeedback({ type: "success", text: action });
      resetForm();
      void queryClient.invalidateQueries({ queryKey: ["kpi-in-full"] });
    },
    onError: (error: unknown) => {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.inFull.saveError"),
      });
    },
  });

  const onUpload = useCallback(
    async (file: File) => {
      setUploading(true);
      setFeedback(null);
      try {
        const result = await apiUploadKpiInFullExcel(null, file);
        const parts = [
          t("kpi.inFull.uploadResult")
            .replace("{inserted}", String(result.inserted))
            .replace("{updated}", String(result.updated)),
        ];
        if (result.skipped) {
          parts.push(t("kpi.inFull.uploadSkipped").replace("{skipped}", String(result.skipped)));
        }
        setFeedback({ type: "success", text: parts.join(" ") });
        void queryClient.invalidateQueries({ queryKey: ["kpi-in-full"] });
      } catch (error: unknown) {
        setFeedback({
          type: "error",
          text: error instanceof Error ? error.message : t("kpi.inFull.uploadError"),
        });
      } finally {
        setUploading(false);
      }
    },
    [queryClient, t],
  );

  const onDownloadTemplate = useCallback(async () => {
    setDownloading(true);
    try {
      const blob = await apiDownloadKpiInFullTemplate(null);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "kpi_in_full_plantilla.xlsx";
      link.click();
      URL.revokeObjectURL(url);
    } catch (error: unknown) {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.inFull.templateError"),
      });
    } finally {
      setDownloading(false);
    }
  }, [t]);

  const onSubmit = () => {
    setFeedback(null);
    if (!form.orderNumber.trim() || !form.sku.trim()) {
      setFeedback({ type: "error", text: t("kpi.inFull.orderSkuRequired") });
      return;
    }
    createMutation.mutate({
      ...form,
      customer: form.customer.trim(),
      orderNumber: form.orderNumber.trim(),
      sku: form.sku.trim(),
      type: form.type.trim(),
      responsible: form.responsible.trim(),
      status: form.status.trim(),
      comments: form.comments.trim(),
      qty: parseOptionalNumber(qtyInput),
      cost: parseOptionalNumber(costInput),
    });
  };

  const rows = listQuery.data?.rows ?? [];
  const total = listQuery.data?.total ?? 0;
  const visibleKeys = useMemo(() => rows.map(rowKey), [rows]);
  const allVisibleSelected = visibleKeys.length > 0 && visibleKeys.every((key) => selectedKeys.has(key));
  const someVisibleSelected = visibleKeys.some((key) => selectedKeys.has(key));

  useEffect(() => {
    if (!selectAllRef.current) return;
    selectAllRef.current.indeterminate = someVisibleSelected && !allVisibleSelected;
  }, [allVisibleSelected, someVisibleSelected]);

  const loadRowForEdit = useCallback(
    (row: InFullNovedad) => {
      setForm(novedadToForm(row));
      setQtyInput(row.qty == null ? "" : String(row.qty));
      setCostInput(row.cost == null ? "" : String(row.cost));
      setEditingKey(rowKey(row));
      setFeedback(null);
      window.requestAnimationFrame(() => {
        formAnchorRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    },
    [],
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
    () => rows.filter((row) => selectedKeys.has(rowKey(row))),
    [rows, selectedKeys],
  );

  const bulkMutation = useMutation({
    mutationFn: () => {
      const patch: {
        keys: Array<{ orderNumber: string; sku: string }>;
        status?: string;
        type?: string;
        responsible?: string;
      } = {
        keys: selectedRows.map((row) => ({ orderNumber: row.orderNumber, sku: row.sku })),
      };
      if (bulkStatus) patch.status = bulkStatus;
      if (bulkType) patch.type = bulkType;
      if (bulkResponsible) patch.responsible = bulkResponsible;
      if (!patch.status && !patch.type && !patch.responsible) {
        throw new Error(t("kpi.inFull.bulkNeedField"));
      }
      return apiPatchKpiInFullBulk(null, patch);
    },
    onSuccess: (result) => {
      setFeedback({
        type: "success",
        text: t("kpi.inFull.bulkUpdated").replace("{n}", String(result.updated)),
      });
      setSelectedKeys(new Set());
      setBulkStatus("");
      setBulkType("");
      setBulkResponsible("");
      void queryClient.invalidateQueries({ queryKey: ["kpi-in-full"] });
    },
    onError: (error: unknown) => {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.inFull.saveError"),
      });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (keys: Array<{ orderNumber: string; sku: string }>) => apiDeleteKpiInFull(null, keys),
    onSuccess: (result, keys) => {
      setFeedback({
        type: "success",
        text: t("kpi.inFull.deletedCount").replace("{n}", String(result.deleted)),
      });
      setSelectedKeys(new Set());
      const deleted = new Set(keys.map((key) => rowKey(key)));
      if (editingKey && deleted.has(editingKey)) {
        resetForm();
      }
      void queryClient.invalidateQueries({ queryKey: ["kpi-in-full"] });
    },
    onError: (error: unknown) => {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("kpi.inFull.deleteError"),
      });
    },
  });

  const requestDelete = useCallback(
    (rows: Array<{ orderNumber: string; sku: string }>) => {
      if (!canDelete || rows.length === 0 || deleteMutation.isPending) return;
      const message =
        rows.length === 1
          ? t("kpi.inFull.deleteConfirmOne")
          : t("kpi.inFull.deleteConfirmMany").replace("{n}", String(rows.length));
      if (!window.confirm(message)) return;
      deleteMutation.mutate(rows.map((row) => ({ orderNumber: row.orderNumber, sku: row.sku })));
    },
    [canDelete, deleteMutation, t],
  );

  const exportRows = useMemo(
    () =>
      rows.map((row: InFullNovedad) => ({
        CUSTOMER: row.customer,
        "REPORT DATE": row.reportDate ?? "",
        "ORDER DATE": row.orderDate ?? "",
        "DESPATCH DATE": row.despatchDate ?? "",
        "RESOLUTION DATE": row.resolutionDate ?? "",
        ORDER: row.orderNumber,
        TYPE: row.type,
        RESPONSIBLE: row.responsible,
        SKU: row.sku,
        QTY: row.qty ?? "",
        COST: row.cost ?? "",
        STATUS: row.status,
        COMMENTS: row.comments,
        SOURCE: row.source,
      })),
    [rows],
  );

  const exportColumns = useMemo(
    () => [
      "CUSTOMER",
      "REPORT DATE",
      "ORDER DATE",
      "DESPATCH DATE",
      "RESOLUTION DATE",
      "ORDER",
      "TYPE",
      "RESPONSIBLE",
      "SKU",
      "QTY",
      "COST",
      "STATUS",
      "COMMENTS",
      "SOURCE",
    ],
    [],
  );

  if (authLoading || !user || !isCompany) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-ledger-ink" />
      </div>
    );
  }

  return (
    <KpiModuleFrame titleKey="kpi.settings.title" subtitleKey="kpi.settings.subtitle">
      <section className="space-y-6">
        <div className="inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
          {t("kpi.inFull.badge")}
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
              {t("kpi.inFull.uploadTitle")}
            </h2>
            <p className="mt-1 text-xs text-quick-gray-light">{t("kpi.inFull.uploadHint")}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={onDownloadTemplate}
              disabled={downloading}
              className="inline-flex items-center gap-2 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-2 text-xs font-semibold text-quick-yellow transition hover:bg-quick-yellow/10 disabled:opacity-50"
            >
              {downloading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              {t("kpi.inFull.downloadTemplate")}
            </button>
            <label
              className={`inline-flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs font-semibold text-white transition hover:bg-white/5 ${
                uploading ? "pointer-events-none opacity-40" : ""
              }`}
            >
              {uploading ? <Loader2 className="h-4 w-4 animate-spin text-ledger-ink" /> : <Upload className="h-4 w-4" />}
              {uploading ? t("kpi.inFull.uploading") : t("kpi.inFull.chooseFile")}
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
            {t("kpi.inFull.columnsLabel")}: CUSTOMER, REPORT DATE, RESOLUTION DATE,
            ORDER, TYPE, RESPONSIBLE, SKU, QTY, COST, STATUS, COMMENTS
          </p>
        </div>

        <div ref={formAnchorRef}>
          <h2 className="font-display text-sm font-bold uppercase tracking-[0.18em] text-quick-yellow">
            {t("kpi.inFull.claimTitle")}
          </h2>
          <p className="mb-4 mt-1 text-sm text-quick-gray-light">{t("kpi.inFull.claimSubtitle")}</p>
          <InFullClaimForm
            form={form}
            qtyInput={qtyInput}
            costInput={costInput}
            clients={clients}
            submitting={createMutation.isPending}
            editing={Boolean(editingKey)}
            onFormChange={setForm}
            onQtyChange={setQtyInput}
            onCostChange={setCostInput}
            onSubmit={onSubmit}
            onCancel={resetForm}
          />
        </div>

        <div className="glass-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/5 p-4">
            <div>
              <h2 className="font-serif text-[20px] font-normal text-ledger-ink">
                {t("kpi.inFull.listTitle")}
              </h2>
              <p className="text-xs text-quick-gray-light">
                {t("kpi.inFull.listCount")
                  .replace("{shown}", String(rows.length))
                  .replace("{total}", String(total))}
              </p>
              <p className="mt-1 text-[11px] text-quick-gray-light">{t("kpi.inFull.bulkHint")}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                className="w-56 rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-1.5 text-xs text-ledger-ink outline-none focus:border-ledger-ink"
                placeholder={t("kpi.inFull.search")}
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
              <TableCsvExportButton
                rows={exportRows}
                columns={exportColumns}
                totalRows={total}
                downloadFilename="kpi-in-full.csv"
              />
            </div>
          </div>

          {listQuery.isLoading ? (
            <div className="flex items-center justify-center py-16">
              <Loader2 className="h-8 w-8 animate-spin text-ledger-ink" />
            </div>
          ) : rows.length === 0 ? (
            <p className="px-5 py-10 text-center text-sm text-quick-gray-light">{t("kpi.inFull.emptyList")}</p>
          ) : (
            <>
              {selectedRows.length > 0 && (
                <div className="flex flex-wrap items-end gap-3 border-b border-white/5 bg-quick-yellow/5 px-4 py-3">
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-quick-yellow">
                    {t("kpi.inFull.selectedCount").replace("{n}", String(selectedRows.length))}
                  </p>
                  <label className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
                    {t("kpi.inFull.labels.status")}
                    <select
                      className="mt-1 block rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1.5 text-xs text-ledger-ink"
                      value={bulkStatus}
                      onChange={(event) => setBulkStatus(event.target.value)}
                    >
                      <option value="">—</option>
                      {IN_FULL_STATUS_OPTIONS.map((status) => (
                        <option key={status} value={status}>
                          {t(`kpi.inFull.status.${status.toLowerCase()}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
                    {t("kpi.inFull.labels.type")}
                    <select
                      className="mt-1 block rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1.5 text-xs text-ledger-ink"
                      value={bulkType}
                      onChange={(event) => setBulkType(event.target.value)}
                    >
                      <option value="">—</option>
                      {IN_FULL_TYPE_OPTIONS.map((type) => (
                        <option key={type} value={type}>
                          {type}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
                    {t("kpi.inFull.labels.responsible")}
                    <select
                      className="mt-1 block rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1.5 text-xs text-ledger-ink"
                      value={bulkResponsible}
                      onChange={(event) => setBulkResponsible(event.target.value)}
                    >
                      <option value="">—</option>
                      {IN_FULL_RESPONSIBLE_OPTIONS.map((option) => (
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
                    className="inline-flex items-center gap-1.5 rounded-lg bg-ledger-ink px-3 py-1.5 text-xs font-semibold text-[#F4F1E8] transition hover:bg-quick-yellow/90 disabled:opacity-50"
                  >
                    {bulkMutation.isPending ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      t("kpi.inFull.applySelected")
                    )}
                  </button>
                  {selectedRows.length === 1 && (
                    <button
                      type="button"
                      onClick={() => loadRowForEdit(selectedRows[0])}
                      className="inline-flex items-center gap-1 rounded-lg border border-quick-yellow/30 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:bg-quick-yellow/10"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                      {t("kpi.inFull.editSelected")}
                    </button>
                  )}
                  {canDelete && (
                    <button
                      type="button"
                      disabled={deleteMutation.isPending}
                      onClick={() => requestDelete(selectedRows)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-red-400/40 bg-red-500/10 px-3 py-1.5 text-xs font-semibold text-red-300 transition hover:bg-red-500/20 disabled:opacity-50"
                    >
                      {deleteMutation.isPending ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" />
                      )}
                      {t("kpi.inFull.deleteSelected")}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setSelectedKeys(new Set())}
                    className="rounded-lg border border-white/15 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-white/5"
                  >
                    {t("kpi.inFull.clearSelection")}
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
                        aria-label={t("kpi.inFull.selectAll")}
                      />
                    </th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.customer")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.order")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.sku")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.type")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.qty")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.cost")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.status")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.responsible")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.reportDate")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.orderDate")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.despatchDate")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.resolutionDate")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.comments")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.fields.source")}</th>
                    <th className="px-3 py-3">{t("kpi.inFull.actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => {
                    const key = rowKey(row);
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
                          aria-label={`${t("kpi.inFull.fields.order")} ${row.orderNumber}`}
                        />
                      </td>
                      <td className="px-3 py-2.5">{formatCell(row.customer)}</td>
                      <td className="px-3 py-2.5 font-medium">{formatCell(row.orderNumber)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.sku)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.type)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.qty)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.cost)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.status)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.responsible)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.reportDate)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.orderDate)}</td>
                      <td className="px-3 py-2.5">{formatCell(row.despatchDate)}</td>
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
                            {t("kpi.inFull.edit")}
                          </button>
                          {canDelete && (
                            <button
                              type="button"
                              disabled={deleteMutation.isPending}
                              onClick={() => requestDelete([row])}
                              className="inline-flex items-center gap-1 rounded-lg border border-red-400/30 px-2 py-1 text-[11px] font-semibold text-red-300 transition hover:bg-red-500/15 disabled:opacity-50"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              {t("kpi.inFull.delete")}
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
    </KpiModuleFrame>
  );
}

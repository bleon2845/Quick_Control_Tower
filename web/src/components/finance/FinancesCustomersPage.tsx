"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Download, Loader2, Plus, Upload, Users, X } from "lucide-react";
import LedgerSelect from "@/components/finance/LedgerSelect";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  apiCommitFinanceCustomer,
  apiCreateFinanceCustomer,
  apiDownloadFinanceTemplate,
  apiInvalidateFinanceCache,
  apiListFinanceCustomers,
  apiUpdateFinanceCustomer,
  apiUploadFinanceFile,
  jobErrorMessage,
  waitForJob,
} from "@/lib/api";
import type { FinanceCustomerCatalogRow, FinanceCustomerCatalogWrite } from "@/types/finance";

type FormMode = "create" | "edit";

type CustomerFormState = {
  nameCustomer: string;
  bdm: string;
  assignedBdm: string;
  customerProfile: string;
  industry: string;
  originCountry: string;
  customerLanguage: string;
  region: string;
};

const EMPTY_FORM: CustomerFormState = {
  nameCustomer: "",
  bdm: "",
  assignedBdm: "",
  customerProfile: "",
  industry: "",
  originCountry: "",
  customerLanguage: "",
  region: "",
};

const FORM_FIELDS: Array<{ key: keyof CustomerFormState; labelKey: string }> = [
  { key: "nameCustomer", labelKey: "finance.customerCatalog.nameCustomer" },
  { key: "bdm", labelKey: "finance.customerCatalog.bdm" },
  { key: "assignedBdm", labelKey: "finance.customerCatalog.assignedBdm" },
  { key: "customerProfile", labelKey: "finance.customerCatalog.customerProfile" },
  { key: "industry", labelKey: "finance.customerCatalog.industry" },
  { key: "originCountry", labelKey: "finance.customerCatalog.originCountry" },
  { key: "customerLanguage", labelKey: "finance.customerCatalog.customerLanguage" },
  { key: "region", labelKey: "finance.customerCatalog.region" },
];

const CATALOG_FILE_COLUMNS: Array<{
  header: string;
  key: keyof FinanceCustomerCatalogRow;
}> = [
  { header: "NAME CUSTOMER", key: "nameCustomer" },
  { header: "BDM", key: "bdm" },
  { header: "ASSIGNED BDM", key: "assignedBdm" },
  { header: "CUSTOMER PROFILE", key: "customerProfile" },
  { header: "INDUSTRY", key: "industry" },
  { header: "ORIGIN COUNTRY", key: "originCountry" },
  { header: "CUSTOMER LANGUAGE", key: "customerLanguage" },
  { header: "REGION", key: "region" },
];

const TABLE_COLUMNS: Array<{ key: keyof FinanceCustomerCatalogRow; labelKey: string }> = [
  { key: "nameCustomer", labelKey: "finance.customerCatalog.nameCustomer" },
  { key: "bdm", labelKey: "finance.customerCatalog.bdm" },
  { key: "assignedBdm", labelKey: "finance.customerCatalog.assignedBdm" },
  { key: "customerProfile", labelKey: "finance.customerCatalog.customerProfile" },
  { key: "industry", labelKey: "finance.customerCatalog.industry" },
  { key: "originCountry", labelKey: "finance.customerCatalog.originCountry" },
  { key: "customerLanguage", labelKey: "finance.customerCatalog.customerLanguage" },
  { key: "region", labelKey: "finance.customerCatalog.region" },
  { key: "createdAt", labelKey: "finance.customerCatalog.createdAt" },
  { key: "createdBy", labelKey: "finance.customerCatalog.createdBy" },
  { key: "updatedAt", labelKey: "finance.customerCatalog.updatedAt" },
  { key: "updatedBy", labelKey: "finance.customerCatalog.updatedBy" },
];

function formatStamp(value: string | null, locale: string): string {
  if (!value) return "—";
  try {
    return new Intl.DateTimeFormat(locale === "en" ? "en-US" : "es-CO", {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(value));
  } catch {
    return value;
  }
}

function toForm(row: FinanceCustomerCatalogRow): CustomerFormState {
  return {
    nameCustomer: row.nameCustomer,
    bdm: row.bdm,
    assignedBdm: row.assignedBdm,
    customerProfile: row.customerProfile,
    industry: row.industry,
    originCountry: row.originCountry,
    customerLanguage: row.customerLanguage,
    region: row.region,
  };
}

function selectOptions(allLabel: string, values: string[]): Array<{ value: string; label: string }> {
  return [{ value: "", label: allLabel }, ...values.map((value) => ({ value, label: value }))];
}

function escapeCsvCell(value: string): string {
  if (/[",\n\r]/.test(value)) return `"${value.replace(/"/g, '""')}"`;
  return value;
}

function catalogRowsToCsv(rows: FinanceCustomerCatalogRow[]): string {
  const header = CATALOG_FILE_COLUMNS.map((column) => column.header).join(",");
  const body = rows.map((row) =>
    CATALOG_FILE_COLUMNS.map((column) => escapeCsvCell(String(row[column.key] ?? ""))).join(","),
  );
  return [header, ...body].join("\r\n");
}

function downloadTextFile(filename: string, contents: string, mime: string): void {
  const blob = new Blob([contents], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function FinancesCustomersPage() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const { t, locale } = useTranslation();
  const router = useRouter();
  const queryClient = useQueryClient();

  const [customer, setCustomer] = useState("");
  const [bdm, setBdm] = useState("");
  const [assignedBdm, setAssignedBdm] = useState("");
  const [formMode, setFormMode] = useState<FormMode | null>(null);
  const [originalName, setOriginalName] = useState<string | null>(null);
  const [form, setForm] = useState<CustomerFormState>(EMPTY_FORM);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [pendingRows, setPendingRows] = useState(0);
  const [bulkBusy, setBulkBusy] = useState<"upload" | "commit" | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!authLoading && user?.userType === "client") {
      router.replace("/platform");
    }
  }, [authLoading, router, user?.userType]);

  const catalogQuery = useQuery({
    queryKey: ["finance", "catalog-customers", customer, bdm, assignedBdm],
    queryFn: () => apiListFinanceCustomers({ customer, bdm, assignedBdm }),
    enabled: !authLoading && isAuthenticated && user?.userType !== "client",
    staleTime: 30_000,
  });

  const rows = catalogQuery.data?.rows ?? [];
  const filterOptions = catalogQuery.data?.filters ?? { customers: [], bdms: [], assignedBdms: [] };

  const formValid = useMemo(() => {
    if (formMode === "edit") {
      return form.nameCustomer.trim().length > 0;
    }
    return FORM_FIELDS.every((field) => form[field.key].trim().length > 0);
  }, [form, formMode]);

  const closeModal = useCallback(() => {
    setFormMode(null);
    setOriginalName(null);
    setForm(EMPTY_FORM);
  }, []);

  const openCreate = useCallback(() => {
    setFormMode("create");
    setOriginalName(null);
    setForm(EMPTY_FORM);
    setFeedback(null);
  }, []);

  const openEdit = useCallback((row: FinanceCustomerCatalogRow) => {
    setFormMode("edit");
    setOriginalName(row.nameCustomer);
    setForm(toForm(row));
    setFeedback(null);
  }, []);

  const createMutation = useMutation({
    mutationFn: (body: FinanceCustomerCatalogWrite) => apiCreateFinanceCustomer(body),
    onSuccess: async () => {
      setFeedback({ type: "success", text: t("finance.customerCatalog.created") });
      closeModal();
      await queryClient.invalidateQueries({ queryKey: ["finance", "catalog-customers"] });
    },
    onError: (error: Error) => {
      setFeedback({ type: "error", text: error.message });
    },
  });

  const updateMutation = useMutation({
    mutationFn: (body: FinanceCustomerCatalogWrite) => apiUpdateFinanceCustomer(body),
    onSuccess: async () => {
      setFeedback({ type: "success", text: t("finance.customerCatalog.updated") });
      closeModal();
      await queryClient.invalidateQueries({ queryKey: ["finance", "catalog-customers"] });
    },
    onError: (error: Error) => {
      setFeedback({ type: "error", text: error.message });
    },
  });

  const isSubmitting = createMutation.isPending || updateMutation.isPending;
  const bulkDisabled = isSubmitting || bulkBusy != null;

  const downloadTemplate = useCallback(async () => {
    if (bulkDisabled) return;
    setFeedback(null);
    try {
      const blob = await apiDownloadFinanceTemplate(null, "customer");
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "customer_quickbooks_template.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("finance.customerCatalog.bulkHint"),
      });
    }
  }, [bulkDisabled, t]);

  const downloadCatalog = useCallback(async () => {
    if (bulkDisabled) return;
    setFeedback(null);
    try {
      const data = await apiListFinanceCustomers({});
      const csv = `\uFEFF${catalogRowsToCsv(data.rows)}`;
      downloadTextFile("customer_quickbooks_catalog.csv", csv, "text/csv;charset=utf-8");
    } catch (error) {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("finance.customerCatalog.bulkHint"),
      });
    }
  }, [bulkDisabled, t]);

  const handleBulkFile = useCallback(
    async (file: File) => {
      if (bulkDisabled) return;
      setFeedback(null);
      setBulkBusy("upload");
      try {
        const accepted = await apiUploadFinanceFile(null, "customer", file);
        const job = await waitForJob(accepted.id);
        if (job.status === "failed") {
          throw new Error(jobErrorMessage(job.error));
        }
        setPendingRows(Number(job.result?.rows ?? 0));
      } catch (error) {
        setPendingRows(0);
        setFeedback({
          type: "error",
          text: error instanceof Error ? error.message : t("finance.customerCatalog.bulkHint"),
        });
      } finally {
        setBulkBusy(null);
        if (fileInputRef.current) fileInputRef.current.value = "";
      }
    },
    [bulkDisabled, t],
  );

  const applyBulkFile = useCallback(async () => {
    if (bulkDisabled || pendingRows <= 0) return;
    setFeedback(null);
    setBulkBusy("commit");
    try {
      const accepted = await apiCommitFinanceCustomer();
      const job = await waitForJob(accepted.id);
      if (job.status === "failed") {
        throw new Error(jobErrorMessage(job.error));
      }
      const updated = Number(job.result?.updated ?? pendingRows);
      setPendingRows(0);
      setFeedback({
        type: "success",
        text: t("finance.customerCatalog.bulkUpdated").replace("{n}", updated.toLocaleString()),
      });
      await apiInvalidateFinanceCache();
      await queryClient.invalidateQueries({ queryKey: ["finance", "catalog-customers"] });
    } catch (error) {
      setFeedback({
        type: "error",
        text: error instanceof Error ? error.message : t("finance.customerCatalog.bulkHint"),
      });
    } finally {
      setBulkBusy(null);
    }
  }, [bulkDisabled, pendingRows, queryClient, t]);

  const submitForm = useCallback(() => {
    if (!formValid || isSubmitting) return;
    const body: FinanceCustomerCatalogWrite = {
      nameCustomer: form.nameCustomer.trim(),
      bdm: form.bdm.trim(),
      assignedBdm: form.assignedBdm.trim(),
      customerProfile: form.customerProfile.trim(),
      industry: form.industry.trim(),
      originCountry: form.originCountry.trim(),
      customerLanguage: form.customerLanguage.trim(),
      region: form.region.trim(),
    };
    if (formMode === "create") {
      createMutation.mutate(body);
      return;
    }
    if (formMode === "edit" && originalName) {
      updateMutation.mutate({ ...body, originalNameCustomer: originalName });
    }
  }, [createMutation, form, formMode, formValid, isSubmitting, originalName, updateMutation]);

  useEffect(() => {
    if (!formMode) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !isSubmitting) closeModal();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [closeModal, formMode, isSubmitting]);

  if (authLoading || user?.userType === "client") {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-ledger-ink-3" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
          <p className="max-w-2xl text-sm text-ledger-ink-2">{t("finance.customerCatalog.bulkHint")}</p>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void downloadTemplate()}
              disabled={bulkDisabled}
              className="btn-secondary"
            >
              <Download className="h-4 w-4" strokeWidth={1.75} />
              {t("finance.customerCatalog.downloadTemplate")}
            </button>
            <button
              type="button"
              onClick={() => void downloadCatalog()}
              disabled={bulkDisabled}
              className="btn-secondary"
            >
              <Download className="h-4 w-4" strokeWidth={1.75} />
              {t("finance.customerCatalog.downloadCatalog")}
            </button>
            <label
              className={`btn-secondary ${bulkDisabled ? "pointer-events-none opacity-40" : "cursor-pointer"}`}
            >
              {bulkBusy === "upload" ? (
                <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.75} />
              ) : (
                <Upload className="h-4 w-4" strokeWidth={1.75} />
              )}
              {bulkBusy === "upload"
                ? t("finance.customerCatalog.uploading")
                : t("finance.customerCatalog.chooseFile")}
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,.xlsx,.xls"
                className="hidden"
                disabled={bulkDisabled}
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void handleBulkFile(file);
                }}
              />
            </label>
            <button
              type="button"
              onClick={() => void applyBulkFile()}
              disabled={bulkDisabled || pendingRows <= 0}
              className="btn-primary"
            >
              {bulkBusy === "commit" ? (
                <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.75} />
              ) : null}
              {bulkBusy === "commit"
                ? t("finance.customerCatalog.updatingFile")
                : t("finance.customerCatalog.updateFromFile")}
            </button>
          </div>
          {pendingRows > 0 && bulkBusy !== "commit" ? (
            <p className="text-xs text-ledger-ink-3">
              {t("finance.customerCatalog.fileReady").replace("{n}", pendingRows.toLocaleString())}
            </p>
          ) : null}
        </div>
        <button type="button" onClick={openCreate} disabled={bulkDisabled} className="btn-primary self-start">
          <Plus className="h-4 w-4" strokeWidth={1.75} />
          {t("finance.customerCatalog.create")}
        </button>
      </div>

      {feedback && (
        <div
          className={`flex items-start gap-3 rounded-[6px] border px-4 py-3 text-sm ${
            feedback.type === "error"
              ? "border-red-300 bg-red-50 text-red-800"
              : "border-emerald-300 bg-emerald-50 text-emerald-800"
          }`}
        >
          {feedback.type === "error" ? (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      <div className="fin-table-wrap rounded-lg border border-ledger-rule">
        <div className="flex items-center gap-2 border-b border-ledger-rule px-4 py-3">
          <Users className="h-4 w-4 text-ledger-ink-2" strokeWidth={1.75} />
          <h3 className="text-sm font-semibold tracking-wide text-ledger-ink">
            {t("finance.customerCatalog.title")}
          </h3>
          <span className="text-xs text-ledger-ink-3">{rows.length.toLocaleString()}</span>
        </div>

        <div className="grid gap-3 border-b border-ledger-rule px-4 py-4 sm:grid-cols-3">
          <label className="block space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
              {t("finance.customerCatalog.filterCustomer")}
            </span>
            <LedgerSelect
              value={customer}
              onChange={setCustomer}
              options={selectOptions(t("finance.customerCatalog.all"), filterOptions.customers)}
              ariaLabel={t("finance.customerCatalog.filterCustomer")}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
              {t("finance.customerCatalog.filterBdm")}
            </span>
            <LedgerSelect
              value={bdm}
              onChange={setBdm}
              options={selectOptions(t("finance.customerCatalog.all"), filterOptions.bdms)}
              ariaLabel={t("finance.customerCatalog.filterBdm")}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
              {t("finance.customerCatalog.filterAssignedBdm")}
            </span>
            <LedgerSelect
              value={assignedBdm}
              onChange={setAssignedBdm}
              options={selectOptions(t("finance.customerCatalog.all"), filterOptions.assignedBdms)}
              ariaLabel={t("finance.customerCatalog.filterAssignedBdm")}
            />
          </label>
        </div>

        {catalogQuery.isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-8 w-8 animate-spin text-ledger-ink-3" />
          </div>
        ) : rows.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-ledger-ink-2">
            {t("finance.customerCatalog.empty")}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="fin-table fin-table-catalog min-w-[1280px]">
              <thead>
                <tr>
                  {TABLE_COLUMNS.map((column) => (
                    <th key={column.key} className="fin-left">
                      {t(column.labelKey)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.nameCustomer}
                    className="cursor-pointer"
                    onClick={() => openEdit(row)}
                  >
                    {TABLE_COLUMNS.map((column) => {
                      const value = row[column.key];
                      const display =
                        column.key === "createdAt" || column.key === "updatedAt"
                          ? formatStamp(typeof value === "string" ? value : null, locale)
                          : value || "—";
                      return (
                        <td key={column.key} className="fin-left">
                          {display}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {formMode ? (
        <div
          className="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-4"
          role="presentation"
          onClick={() => {
            if (!isSubmitting) closeModal();
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="customer-catalog-modal-title"
            className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-[8px] border border-ledger-rule bg-white p-6 shadow-[0_16px_40px_rgba(28,27,25,0.18)]"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-4 flex items-start justify-between gap-3">
              <div>
                <h2
                  id="customer-catalog-modal-title"
                  className="font-serif text-xl text-ledger-ink"
                >
                  {formMode === "create"
                    ? t("finance.customerCatalog.createTitle")
                    : t("finance.customerCatalog.editTitle")}
                </h2>
                {formMode === "create" ? (
                  <p className="mt-1 text-xs text-ledger-ink-2">
                    {t("finance.customerCatalog.requiredHint")}
                  </p>
                ) : null}
              </div>
              <button
                type="button"
                onClick={closeModal}
                disabled={isSubmitting}
                className="rounded-[4px] p-2 text-ledger-ink-2 transition hover:bg-ledger-paper hover:text-ledger-ink disabled:opacity-40"
                aria-label={t("finance.customerCatalog.cancel")}
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              className="grid gap-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                submitForm();
              }}
            >
              {FORM_FIELDS.map((field) => (
                <label key={field.key} className="block space-y-1.5">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
                    {t(field.labelKey)}
                    {formMode === "create" || field.key === "nameCustomer" ? " *" : ""}
                  </span>
                  <input
                    type="text"
                    value={form[field.key]}
                    onChange={(event) =>
                      setForm((current) => ({ ...current, [field.key]: event.target.value }))
                    }
                    required={formMode === "create" || field.key === "nameCustomer"}
                    className="w-full rounded-[6px] border border-ledger-rule bg-white px-3 py-2 text-sm text-ledger-ink outline-none focus:border-ledger-ink"
                  />
                </label>
              ))}
              <div className="flex gap-3 sm:col-span-2">
                <button
                  type="submit"
                  disabled={!formValid || isSubmitting}
                  className="btn-primary disabled:opacity-40"
                >
                  {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                  {formMode === "create"
                    ? t("finance.customerCatalog.save")
                    : t("finance.customerCatalog.update")}
                </button>
                <button
                  type="button"
                  onClick={closeModal}
                  disabled={isSubmitting}
                  className="btn-secondary disabled:opacity-40"
                >
                  {t("finance.customerCatalog.cancel")}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </div>
  );
}

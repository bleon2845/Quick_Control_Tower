"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Download, Loader2, Plus, Upload, Users } from "lucide-react";
import { CabinaSelect } from "@/features/finance/components/CabinaSelect";
import { Button } from "@/shared/ui/button";
import { PageHeader } from "@/shared/ui/page-header";
import { Modal } from "@/shared/ui/modal";
import { TextField } from "@/shared/ui/field";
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
        <Loader2 className="h-8 w-8 animate-spin text-cabina-t3" />
      </div>
    );
  }

  return (
    <div data-theme="cabina" className="-m-3 min-h-full space-y-6 bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader title={t("finance.customerCatalog.title")} subtitle={t("finance.customerCatalog.subtitle")} />
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
          <p className="max-w-2xl text-sm text-cabina-t2">{t("finance.customerCatalog.bulkHint")}</p>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => void downloadTemplate()}
              disabled={bulkDisabled}
              icon={<Download className="h-4 w-4" strokeWidth={1.75} />}
            >
              {t("finance.customerCatalog.downloadTemplate")}
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => void downloadCatalog()}
              disabled={bulkDisabled}
              icon={<Download className="h-4 w-4" strokeWidth={1.75} />}
            >
              {t("finance.customerCatalog.downloadCatalog")}
            </Button>
            <label
              className={`inline-flex h-8 items-center gap-[7px] rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1 hover:bg-cabina-s2 ${bulkDisabled ? "pointer-events-none opacity-40" : "cursor-pointer"}`}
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
            <Button
              type="button"
              variant="primary"
              onClick={() => void applyBulkFile()}
              disabled={bulkDisabled || pendingRows <= 0}
              busy={bulkBusy === "commit"}
            >
              {bulkBusy === "commit"
                ? t("finance.customerCatalog.updatingFile")
                : t("finance.customerCatalog.updateFromFile")}
            </Button>
          </div>
          {pendingRows > 0 && bulkBusy !== "commit" ? (
            <p className="text-xs text-cabina-t3">
              {t("finance.customerCatalog.fileReady").replace("{n}", pendingRows.toLocaleString())}
            </p>
          ) : null}
        </div>
        <Button
          type="button"
          variant="primary"
          onClick={openCreate}
          disabled={bulkDisabled}
          className="self-start"
          icon={<Plus className="h-4 w-4" strokeWidth={1.75} />}
        >
          {t("finance.customerCatalog.create")}
        </Button>
      </div>

      {feedback && (
        <div
          className={`flex items-start gap-3 rounded-[6px] border px-4 py-3 text-sm ${
            feedback.type === "error"
              ? "border-cabina-neg/30 bg-cabina-neg/10 text-cabina-neg"
              : "border-cabina-pos/30 bg-cabina-pos/10 text-cabina-pos"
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

      <div className="fin-table-wrap rounded-lg border border-cabina-b1">
        <div className="flex items-center gap-2 border-b border-cabina-b1 px-4 py-3">
          <Users className="h-4 w-4 text-cabina-t2" strokeWidth={1.75} />
          <h3 className="text-sm font-semibold tracking-wide text-cabina-t1">
            {t("finance.customerCatalog.title")}
          </h3>
          <span className="text-xs text-cabina-t3">{rows.length.toLocaleString()}</span>
        </div>

        <div className="grid gap-3 border-b border-cabina-b1 px-4 py-4 sm:grid-cols-3">
          <label className="block space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-cabina-t3">
              {t("finance.customerCatalog.filterCustomer")}
            </span>
            <CabinaSelect
              value={customer}
              onChange={setCustomer}
              options={selectOptions(t("finance.customerCatalog.all"), filterOptions.customers)}
              ariaLabel={t("finance.customerCatalog.filterCustomer")}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-cabina-t3">
              {t("finance.customerCatalog.filterBdm")}
            </span>
            <CabinaSelect
              value={bdm}
              onChange={setBdm}
              options={selectOptions(t("finance.customerCatalog.all"), filterOptions.bdms)}
              ariaLabel={t("finance.customerCatalog.filterBdm")}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-cabina-t3">
              {t("finance.customerCatalog.filterAssignedBdm")}
            </span>
            <CabinaSelect
              value={assignedBdm}
              onChange={setAssignedBdm}
              options={selectOptions(t("finance.customerCatalog.all"), filterOptions.assignedBdms)}
              ariaLabel={t("finance.customerCatalog.filterAssignedBdm")}
            />
          </label>
        </div>

        {catalogQuery.isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-8 w-8 animate-spin text-cabina-t3" />
          </div>
        ) : rows.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-cabina-t2">
            {t("finance.customerCatalog.empty")}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="finance-cabina-table w-full min-w-[1280px] text-left text-[0.75rem]">
              <thead>
                <tr>
                  {TABLE_COLUMNS.map((column) => (
                    <th key={column.key} className="whitespace-nowrap px-3 py-2 text-left">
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
                        <td key={column.key} className="whitespace-nowrap px-3 py-2 text-left text-cabina-t1">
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

      <Modal
        open={formMode != null}
        title={
          formMode === "create"
            ? t("finance.customerCatalog.createTitle")
            : t("finance.customerCatalog.editTitle")
        }
        closeLabel={t("finance.customerCatalog.cancel")}
        onClose={() => {
          if (!isSubmitting) closeModal();
        }}
        panelClassName="max-h-[90vh] max-w-3xl overflow-y-auto"
      >
        {formMode === "create" ? (
          <p className="mb-4 text-xs text-cabina-t2">{t("finance.customerCatalog.requiredHint")}</p>
        ) : null}
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault();
            submitForm();
          }}
        >
          {FORM_FIELDS.map((field) => (
            <label key={field.key} className="block space-y-1.5">
              <span className="text-[13px] font-semibold text-cabina-t2">
                {t(field.labelKey)}
                {formMode === "create" || field.key === "nameCustomer" ? (
                  <span className="text-cabina-neg"> *</span>
                ) : null}
              </span>
              <TextField
                value={form[field.key]}
                onChange={(event) =>
                  setForm((current) => ({ ...current, [field.key]: event.target.value }))
                }
                required={formMode === "create" || field.key === "nameCustomer"}
                aria-label={t(field.labelKey)}
              />
            </label>
          ))}
          <div className="flex gap-3 sm:col-span-2">
            <Button type="submit" variant="primary" disabled={!formValid || isSubmitting} busy={isSubmitting}>
              {formMode === "create" ? t("finance.customerCatalog.save") : t("finance.customerCatalog.update")}
            </Button>
            <Button type="button" variant="secondary" onClick={closeModal} disabled={isSubmitting}>
              {t("finance.customerCatalog.cancel")}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

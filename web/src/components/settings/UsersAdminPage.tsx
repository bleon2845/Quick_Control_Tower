"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  Mail,
  Pencil,
  Plus,
  Trash2,
  Users,
  X,
} from "lucide-react";
import {
  apiCreateAdminUser,
  apiDeleteAdminUser,
  apiListActiveClients,
  apiListAdminFeatures,
  apiListAdminProfiles,
  apiListAdminUsers,
  apiResendAdminInvite,
  apiUpdateAdminUser,
} from "@/lib/api";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import type {
  AdminUser,
  AssignableProfile,
  FeatureAccess,
  FeatureCatalogItem,
} from "@/types/admin-users";

type FormMode = "create" | "edit" | null;

type FeatureDraft = {
  pageKey: string;
  featureKey: string;
  canRead: boolean;
  canWrite: boolean;
};

type UserFormState = {
  firstName: string;
  lastName: string;
  email: string;
  profileId: string;
  clientShortname: string;
  features: FeatureDraft[];
};

const EMPTY_FORM: UserFormState = {
  firstName: "",
  lastName: "",
  email: "",
  profileId: "",
  clientShortname: "",
  features: [],
};

const PAGE_SECTION_LABELS: Record<string, { es: string; en: string }> = {
  brokerage: { es: "Brokerage", en: "Brokerage" },
  commercial: { es: "Commercial", en: "Commercial" },
  customer_kpi: { es: "Customer KPI", en: "Customer KPI" },
  finances: { es: "Finances", en: "Finances" },
  warehouse: { es: "Warehouse", en: "Warehouse" },
  rates: { es: "Rates", en: "Rates" },
  settings: { es: "Settings", en: "Settings" },
};

function profileLabel(profile: AssignableProfile, locale: string): string {
  return locale === "en" ? profile.displayNameEn : profile.displayNameEs;
}

function catalogLabel(item: FeatureCatalogItem, locale: string): string {
  return locale === "en" ? item.labelEn : item.labelEs;
}

function pageSectionLabel(pageKey: string, locale: string): string {
  const meta = PAGE_SECTION_LABELS[pageKey];
  if (!meta) return pageKey.replace(/_/g, " ");
  return locale === "en" ? meta.en : meta.es;
}

function formatDate(value: string | null, locale: string): string {
  if (!value) return "";
  try {
    return new Intl.DateTimeFormat(locale === "en" ? "en-US" : "es-CO", {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(value));
  } catch {
    return value;
  }
}

function isClientProfile(profiles: AssignableProfile[], profileId: string): boolean {
  const profile = profiles.find((p) => String(p.id) === profileId);
  return profile?.name === "client_viewer";
}

function isAnalystProfile(profiles: AssignableProfile[], profileId: string): boolean {
  const profile = profiles.find((p) => String(p.id) === profileId);
  return profile?.name === "company_analyst";
}

function featuresFromUser(
  record: AdminUser,
  catalog: FeatureCatalogItem[] = [],
): FeatureDraft[] {
  const adminOnlyKeys = new Set(
    catalog.filter((item) => item.adminOnly).map((item) => `${item.pageKey}::${item.featureKey}`),
  );
  return (record.features ?? [])
    .filter((f) => f.canRead || f.canWrite)
    .filter((f) => !adminOnlyKeys.has(`${f.pageKey}::${f.featureKey}`))
    .map((f) => ({
      pageKey: f.pageKey,
      featureKey: f.featureKey,
      canRead: Boolean(f.canRead || f.canWrite),
      canWrite: Boolean(f.canWrite),
    }));
}

function toTitleCase(value: string): string {
  return value.replace(/\S+/g, (word) => {
    if (word.length <= 1) return word.toUpperCase();
    return word.charAt(0).toUpperCase() + word.slice(1);
  });
}

export default function UsersAdminPage() {
  const { isAuthenticated, user, hasPermission } = useAuth();
  const { t, locale } = useTranslation();
  const router = useRouter();
  const queryClient = useQueryClient();

  const [formMode, setFormMode] = useState<FormMode>(null);
  const [editingUser, setEditingUser] = useState<AdminUser | null>(null);
  const [form, setForm] = useState<UserFormState>(EMPTY_FORM);
  const [activeModuleTab, setActiveModuleTab] = useState<string>("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error" | "info"; text: string } | null>(
    null,
  );
  const [devCode, setDevCode] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);

  const canManage = hasPermission("users");

  useEffect(() => {
    if (user && !canManage) {
      router.replace("/platform");
    }
  }, [user, canManage, router]);

  const usersQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiListAdminUsers(),
    enabled: Boolean(isAuthenticated && canManage),
  });

  const profilesQuery = useQuery({
    queryKey: ["admin-profiles"],
    queryFn: () => apiListAdminProfiles(),
    enabled: Boolean(isAuthenticated && canManage),
  });

  const clientsQuery = useQuery({
    queryKey: ["admin-clients"],
    queryFn: () => apiListActiveClients(),
    enabled: Boolean(isAuthenticated && canManage),
  });

  const featuresQuery = useQuery({
    queryKey: ["admin-features"],
    queryFn: () => apiListAdminFeatures(),
    enabled: Boolean(isAuthenticated && canManage),
  });

  const profiles = profilesQuery.data ?? [];
  const clients = clientsQuery.data ?? [];
  const users = usersQuery.data ?? [];
  const catalog = featuresQuery.data ?? [];

  const showClientField = isClientProfile(profiles, form.profileId);
  const showFeatureMatrix = isAnalystProfile(profiles, form.profileId);
  const selectedClient = clients.find((c) => c.shortName === form.clientShortname);

  const moduleTabs = useMemo(() => {
    const keys: string[] = [];
    for (const item of catalog) {
      if (!keys.includes(item.pageKey)) keys.push(item.pageKey);
    }
    return keys;
  }, [catalog]);

  const activeModuleFeatures = useMemo(
    () => catalog.filter((item) => item.pageKey === activeModuleTab),
    [catalog, activeModuleTab],
  );

  useEffect(() => {
    if (!showFeatureMatrix) return;
    if (!activeModuleTab || !moduleTabs.includes(activeModuleTab)) {
      setActiveModuleTab(moduleTabs[0] ?? "");
    }
  }, [showFeatureMatrix, moduleTabs, activeModuleTab]);

  const openCreate = useCallback(() => {
    setFormMode("create");
    setEditingUser(null);
    setForm(EMPTY_FORM);
    setActiveModuleTab("");
    setDevCode(null);
    setFeedback(null);
    setDeleteTarget(null);
  }, []);

  const openEdit = useCallback(
    (record: AdminUser) => {
      const latest = users.find((u) => u.id === record.id) ?? record;
      setFormMode("edit");
      setEditingUser(latest);
      setForm({
        firstName: latest.firstName ?? "",
        lastName: latest.lastName ?? "",
        email: latest.email,
        profileId: latest.profileId ? String(latest.profileId) : "",
        clientShortname: latest.clientShortname ?? "",
        features: featuresFromUser(latest, catalog),
      });
      setActiveModuleTab("");
      setDevCode(null);
      setFeedback(null);
      setDeleteTarget(null);
    },
    [catalog, users],
  );

  const closeForm = useCallback(() => {
    setFormMode(null);
    setEditingUser(null);
    setForm(EMPTY_FORM);
    setActiveModuleTab("");
  }, []);

  const featureState = useCallback(
    (pageKey: string, featureKey: string): FeatureDraft | undefined =>
      form.features.find((f) => f.pageKey === pageKey && f.featureKey === featureKey),
    [form.features],
  );

  const setFeatureFlag = useCallback(
    (item: FeatureCatalogItem, field: "canRead" | "canWrite", value: boolean) => {
      if (item.adminOnly) return;
      setForm((prev) => {
        const existing = prev.features.find(
          (f) => f.pageKey === item.pageKey && f.featureKey === item.featureKey,
        );
        let next: FeatureDraft = existing
          ? { ...existing }
          : {
              pageKey: item.pageKey,
              featureKey: item.featureKey,
              canRead: false,
              canWrite: false,
            };

        if (field === "canRead") {
          next.canRead = value;
          if (!value) next.canWrite = false;
        } else {
          next.canWrite = value && item.allowWrite;
          if (value) next.canRead = true;
        }

        const others = prev.features.filter(
          (f) => !(f.pageKey === item.pageKey && f.featureKey === item.featureKey),
        );
        if (!next.canRead && !next.canWrite) {
          return { ...prev, features: others };
        }
        return { ...prev, features: [...others, next] };
      });
    },
    [],
  );

  const buildFeaturesPayload = useCallback(
    (draft: FeatureDraft[], analyst: boolean): FeatureAccess[] => {
      if (!analyst) return [];
      const adminOnlyKeys = new Set(
        catalog.filter((item) => item.adminOnly).map((item) => `${item.pageKey}::${item.featureKey}`),
      );
      return draft
        .filter(
          (f) =>
            (f.canRead || f.canWrite) &&
            !adminOnlyKeys.has(`${f.pageKey}::${f.featureKey}`),
        )
        .map((f) => ({
          pageKey: f.pageKey,
          featureKey: f.featureKey,
          canRead: f.canRead || f.canWrite,
          canWrite: f.canWrite,
        }));
    },
    [catalog],
  );

  const grantedModuleKeys = useMemo(
    () => new Set(form.features.filter((f) => f.canRead || f.canWrite).map((f) => f.pageKey)),
    [form.features],
  );

  const createMutation = useMutation({
    mutationFn: (payload: Parameters<typeof apiCreateAdminUser>[1]) =>
      apiCreateAdminUser(null, payload),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      setFeedback({
        type: "success",
        text: toTitleCase(
          result.inviteSent ? t("adminUsers.inviteSent") : t("adminUsers.createSuccess"),
        ),
      });
      if (result.devInviteCode) setDevCode(result.devInviteCode);
      if (result.warning) {
        setFeedback({ type: "info", text: toTitleCase(result.warning) });
      }
      closeForm();
    },
    onError: (err: Error) => {
      setFeedback({ type: "error", text: toTitleCase(err.message) });
    },
  });

  const updateMutation = useMutation({
    mutationFn: (input: { userId: number; payload: Parameters<typeof apiUpdateAdminUser>[2] }) =>
      apiUpdateAdminUser(null, input.userId, input.payload),
    onSuccess: async (updated) => {
      queryClient.setQueryData<AdminUser[]>(["admin-users"], (current) => {
        if (!current) return current;
        return current.map((row) => (row.id === updated.id ? { ...row, ...updated } : row));
      });
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      await usersQuery.refetch();
      setFeedback({ type: "success", text: toTitleCase(t("adminUsers.updateSuccess")) });
      closeForm();
    },
    onError: (err: Error) => {
      setFeedback({
        type: "error",
        text: toTitleCase(
          err.message.includes("Session expired")
            ? t("adminUsers.sessionExpired")
            : err.message,
        ),
      });
    },
  });

  const toggleActiveMutation = useMutation({
    mutationFn: ({ record, nextActive }: { record: AdminUser; nextActive: boolean }) =>
      apiUpdateAdminUser(null, record.id, { isActive: nextActive }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err: Error) => {
      setFeedback({ type: "error", text: err.message });
    },
  });

  const resendMutation = useMutation({
    mutationFn: (record: AdminUser) => apiResendAdminInvite(null, record.id),
    onSuccess: (result) => {
      setFeedback({ type: "success", text: toTitleCase(t("adminUsers.inviteResent")) });
      if (result.devInviteCode) setDevCode(result.devInviteCode);
    },
    onError: (err: Error) => {
      setFeedback({ type: "error", text: toTitleCase(err.message) });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (record: AdminUser) => apiDeleteAdminUser(null, record.id),
    onSuccess: async () => {
      setDeleteTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      await usersQuery.refetch();
      setFeedback({ type: "success", text: toTitleCase(t("adminUsers.deleteSuccess")) });
    },
    onError: (err: Error) => {
      setFeedback({
        type: "error",
        text: toTitleCase(
          err.message.includes("Session expired")
            ? t("adminUsers.sessionExpired")
            : err.message,
        ),
      });
    },
  });

  const isSubmitting = createMutation.isPending || updateMutation.isPending;

  const formValid = useMemo(() => {
    if (!form.firstName.trim() || !form.lastName.trim() || !form.profileId) return false;
    if (formMode === "create" && !form.email.trim()) return false;
    if (showClientField && !form.clientShortname) return false;
    return true;
  }, [form, formMode, showClientField]);

  if (!user || !canManage) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-quick-yellow" />
      </div>
    );
  }

  const isLoading = usersQuery.isLoading || profilesQuery.isLoading || featuresQuery.isLoading;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <ModulePageHeader
        kicker={t("sidebar.settings")}
        title={t("adminUsers.title")}
        subtitle={t("adminUsers.subtitle")}
        aside={
          <button type="button" onClick={openCreate} className="btn-primary shrink-0">
            <Plus className="h-4 w-4" />
            {t("adminUsers.createUser")}
          </button>
        }
      />

      {feedback && (
        <div
          className={`flex items-start gap-3 rounded-[6px] border px-4 py-3 text-sm ${
            feedback.type === "error"
              ? "border-red-300 bg-red-50 text-red-800"
              : feedback.type === "info"
                ? "border-amber-300 bg-amber-50 text-amber-900"
                : "border-emerald-300 bg-emerald-50 text-emerald-800"
          }`}
          role="status"
        >
          {feedback.type === "error" ? (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span className="font-medium">{feedback.text}</span>
        </div>
      )}

      {devCode && (
        <div className="rounded-xl border border-quick-yellow/30 bg-quick-yellow/10 px-4 py-3 text-sm text-quick-yellow">
          <p className="font-semibold">{t("adminUsers.devCode")}</p>
          <p className="mt-1 font-mono text-lg tracking-widest">{devCode}</p>
        </div>
      )}

      <div className="glass-card overflow-hidden">
        <div className="flex items-center gap-2 border-b border-white/5 px-5 py-4">
          <Users className="h-5 w-5 text-quick-yellow" />
          <h2 className="font-semibold text-white">{t("adminUsers.userList")}</h2>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-8 w-8 animate-spin text-quick-yellow" />
          </div>
        ) : users.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-quick-gray-light">{t("adminUsers.emptyList")}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="border-b border-white/5 text-xs uppercase tracking-wide text-quick-gray-light">
                  <th className="px-5 py-3 font-medium">{t("adminUsers.firstName")}</th>
                  <th className="px-5 py-3 font-medium">{t("adminUsers.email")}</th>
                  <th className="px-5 py-3 font-medium">{t("adminUsers.role")}</th>
                  <th className="px-5 py-3 font-medium">{t("adminUsers.client")}</th>
                  <th className="px-5 py-3 font-medium">{t("adminUsers.status")}</th>
                  <th className="px-5 py-3 font-medium">{t("adminUsers.lastLogin")}</th>
                  <th className="px-5 py-3 font-medium">{t("adminUsers.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {users.map((record) => {
                  const profileDisplay =
                    locale === "en" ? record.profileDisplayEn : record.profileDisplayEs;
                  const isSelf = record.id === user.id;
                  return (
                    <tr key={record.id} className="border-b border-white/5 last:border-0">
                      <td className="px-5 py-3 text-white">
                        {[record.firstName, record.lastName].filter(Boolean).join(" ") || "—"}
                        {isSelf && (
                          <span className="ml-2 text-xs text-quick-yellow">({t("adminUsers.you")})</span>
                        )}
                      </td>
                      <td className="px-5 py-3 text-quick-gray-light">{record.email}</td>
                      <td className="px-5 py-3 text-quick-gray-light">{profileDisplay ?? "—"}</td>
                      <td className="px-5 py-3 text-quick-gray-light">
                        {record.clientShortname ?? "—"}
                      </td>
                      <td className="px-5 py-3">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                            record.isActive
                              ? "bg-emerald-500/15 text-emerald-300"
                              : "bg-red-500/15 text-red-300"
                          }`}
                        >
                          {record.isActive ? t("adminUsers.active") : t("adminUsers.inactive")}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-quick-gray-light">
                        {record.lastLoginAt
                          ? formatDate(record.lastLoginAt, locale)
                          : t("adminUsers.pendingActivation")}
                      </td>
                      <td className="px-5 py-3">
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() => openEdit(record)}
                            className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-2.5 py-1.5 text-xs font-medium text-white transition hover:border-quick-yellow/30 hover:bg-white/5"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                            {t("adminUsers.edit")}
                          </button>
                          {!record.lastLoginAt && record.isActive && (
                            <button
                              type="button"
                              disabled={resendMutation.isPending}
                              onClick={() => resendMutation.mutate(record)}
                              className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-2.5 py-1.5 text-xs font-medium text-quick-yellow transition hover:border-quick-yellow/30 hover:bg-white/5"
                            >
                              <Mail className="h-3.5 w-3.5" />
                              {t("adminUsers.resendInvite")}
                            </button>
                          )}
                          {!isSelf && (
                            <button
                              type="button"
                              disabled={toggleActiveMutation.isPending}
                              onClick={() =>
                                toggleActiveMutation.mutate({
                                  record,
                                  nextActive: !record.isActive,
                                })
                              }
                              className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-2.5 py-1.5 text-xs font-medium text-quick-gray-light transition hover:border-white/20 hover:text-white"
                            >
                              {record.isActive
                                ? t("adminUsers.deactivate")
                                : t("adminUsers.activate")}
                            </button>
                          )}
                          {!isSelf && (
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(record)}
                              className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-2.5 py-1.5 text-xs font-medium text-red-300/80 transition hover:border-red-500/30 hover:text-red-200"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              {t("adminUsers.delete")}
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
        )}
      </div>

      {formMode && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4 sm:items-center"
          role="presentation"
          onClick={() => {
            if (!isSubmitting) closeForm();
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="admin-user-modal-title"
            className="my-4 flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden rounded-[8px] border border-ledger-rule bg-white shadow-[0_16px_40px_rgba(28,27,25,0.18)]"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-ledger-rule px-5 py-4">
              <div>
                <h2
                  id="admin-user-modal-title"
                  className="font-serif text-xl text-ledger-ink"
                >
                  {formMode === "create" ? t("adminUsers.createUser") : t("adminUsers.editUser")}
                </h2>
                {editingUser && (
                  <p className="mt-1 text-xs text-ledger-ink-2">{editingUser.email}</p>
                )}
              </div>
              <button
                type="button"
                onClick={closeForm}
                disabled={isSubmitting}
                className="rounded-[4px] p-2 text-ledger-ink-2 transition hover:bg-ledger-paper hover:text-ledger-ink disabled:opacity-40"
                aria-label={t("adminUsers.cancel")}
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              className="flex min-h-0 flex-1 flex-col"
              onSubmit={(e) => {
                e.preventDefault();
                if (!formValid || isSubmitting) return;
                const analyst = isAnalystProfile(profiles, form.profileId);
                const features = buildFeaturesPayload(form.features, analyst);
                if (formMode === "create") {
                  createMutation.mutate({
                    email: form.email.trim(),
                    firstName: form.firstName.trim(),
                    lastName: form.lastName.trim(),
                    profileId: Number(form.profileId),
                    clientShortname: showClientField ? form.clientShortname : null,
                    features,
                  });
                  return;
                }
                if (!editingUser) return;
                updateMutation.mutate({
                  userId: editingUser.id,
                  payload: {
                    firstName: form.firstName.trim(),
                    lastName: form.lastName.trim(),
                    profileId: Number(form.profileId),
                    clientShortname: showClientField ? form.clientShortname : null,
                    features,
                  },
                });
              }}
            >
              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="block space-y-1.5">
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
                      {t("adminUsers.firstName")}
                    </span>
                    <input
                      type="text"
                      value={form.firstName}
                      onChange={(e) => setForm((prev) => ({ ...prev, firstName: e.target.value }))}
                      className="w-full rounded-[6px] border border-ledger-rule bg-white px-3 py-2.5 text-sm text-ledger-ink outline-none focus:border-ledger-ink"
                      required
                    />
                  </label>

                  <label className="block space-y-1.5">
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
                      {t("adminUsers.lastName")}
                    </span>
                    <input
                      type="text"
                      value={form.lastName}
                      onChange={(e) => setForm((prev) => ({ ...prev, lastName: e.target.value }))}
                      className="w-full rounded-[6px] border border-ledger-rule bg-white px-3 py-2.5 text-sm text-ledger-ink outline-none focus:border-ledger-ink"
                      required
                    />
                  </label>

                  <label className="block space-y-1.5 sm:col-span-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
                      {t("adminUsers.email")}
                    </span>
                    <input
                      type="email"
                      value={form.email}
                      onChange={(e) => setForm((prev) => ({ ...prev, email: e.target.value }))}
                      disabled={formMode === "edit"}
                      className="w-full rounded-[6px] border border-ledger-rule bg-white px-3 py-2.5 text-sm text-ledger-ink outline-none focus:border-ledger-ink disabled:bg-ledger-paper disabled:opacity-70"
                      required={formMode === "create"}
                    />
                  </label>

                  <label className="block space-y-1.5 sm:col-span-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
                      {t("adminUsers.role")}
                    </span>
                    <select
                      value={form.profileId}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          profileId: e.target.value,
                          clientShortname: "",
                          features: isAnalystProfile(profiles, e.target.value) ? prev.features : [],
                        }))
                      }
                      className="w-full rounded-[6px] border border-ledger-rule bg-white px-3 py-2.5 text-sm text-ledger-ink outline-none focus:border-ledger-ink"
                      required
                    >
                      <option value="">{t("adminUsers.selectRole")}</option>
                      {profiles.map((profile) => (
                        <option key={profile.id} value={profile.id}>
                          {profileLabel(profile, locale)}
                        </option>
                      ))}
                    </select>
                    <p className="text-xs text-ledger-ink-2">{t("adminUsers.roleHint")}</p>
                  </label>

                  {showClientField && (
                    <label className="block space-y-1.5 sm:col-span-2">
                      <span className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3">
                        {t("adminUsers.client")} *
                      </span>
                      <select
                        value={form.clientShortname}
                        onChange={(e) =>
                          setForm((prev) => ({ ...prev, clientShortname: e.target.value }))
                        }
                        className="w-full rounded-[6px] border border-ledger-rule bg-white px-3 py-2.5 text-sm text-ledger-ink outline-none focus:border-ledger-ink"
                        required
                      >
                        <option value="">{t("adminUsers.selectClient")}</option>
                        {clients.map((client) => (
                          <option key={client.shortName} value={client.shortName}>
                            {client.shortName}
                            {client.name ? ` — ${client.name}` : ""}
                          </option>
                        ))}
                      </select>
                      <p className="text-xs text-ledger-ink-2">{t("adminUsers.clientHint")}</p>
                      {selectedClient && selectedClient.dashboardCount === 0 && (
                        <p className="text-xs text-amber-700">{t("adminUsers.noDashboardsWarning")}</p>
                      )}
                    </label>
                  )}
                </div>

                {showFeatureMatrix && (
                  <div className="overflow-hidden rounded-[6px] border border-ledger-rule">
                    <div className="bg-quick-yellow px-4 py-2.5">
                      <h3 className="text-xs font-bold uppercase tracking-wide text-quick-black">
                        {t("adminUsers.featureMatrix")}
                      </h3>
                      <p className="mt-0.5 text-[11px] text-quick-black/80">
                        {t("adminUsers.featureMatrixHint")}
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-1 border-b border-ledger-rule bg-ledger-paper p-2">
                      {moduleTabs.map((pageKey) => {
                        const selected = pageKey === activeModuleTab;
                        const granted = grantedModuleKeys.has(pageKey);
                        return (
                          <button
                            key={pageKey}
                            type="button"
                            onClick={() => setActiveModuleTab(pageKey)}
                            className={`inline-flex items-center gap-1.5 rounded-[4px] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide transition ${
                              selected
                                ? "bg-quick-yellow text-quick-black"
                                : granted
                                  ? "bg-quick-yellow/35 text-quick-black hover:bg-quick-yellow/50"
                                  : "bg-white text-ledger-ink-2 hover:bg-quick-yellow/30 hover:text-ledger-ink"
                            }`}
                          >
                            {pageSectionLabel(pageKey, locale)}
                            {granted ? (
                              <span
                                className="h-1.5 w-1.5 rounded-full bg-quick-black"
                                aria-hidden
                              />
                            ) : null}
                          </button>
                        );
                      })}
                    </div>

                    <div className="bg-white">
                      <div className="grid grid-cols-[minmax(0,1fr)_4.5rem_4.5rem] gap-x-2 border-b border-gray-200 bg-quick-yellow/40 px-4 py-2 text-[11px] font-bold uppercase tracking-wide text-quick-black">
                        <span>{t("adminUsers.feature")}</span>
                        <span className="text-center">{t("adminUsers.read")}</span>
                        <span className="text-center">{t("adminUsers.write")}</span>
                      </div>
                      {activeModuleFeatures.length === 0 ? (
                        <p className="px-4 py-6 text-center text-sm text-gray-500">
                          {t("adminUsers.featureMatrixHint")}
                        </p>
                      ) : (
                        <ul className="divide-y divide-gray-200">
                          {activeModuleFeatures.map((item) => {
                            const state = featureState(item.pageKey, item.featureKey);
                            const locked = Boolean(item.adminOnly);
                            return (
                              <li
                                key={`${item.pageKey}.${item.featureKey}`}
                                className={`grid grid-cols-[minmax(0,1fr)_4.5rem_4.5rem] items-center gap-x-2 px-4 py-3 text-sm ${
                                  locked ? "bg-ledger-paper/80 opacity-70" : ""
                                }`}
                              >
                                <div className="min-w-0">
                                  <p className="truncate font-medium text-quick-black">
                                    {catalogLabel(item, locale)}
                                  </p>
                                  {locked && (
                                    <p className="mt-0.5 text-[10px] font-semibold uppercase tracking-wide text-quick-black">
                                      {t("adminUsers.adminOnlyFeature")}
                                    </p>
                                  )}
                                </div>
                                <div className="flex justify-center">
                                  <input
                                    type="checkbox"
                                    checked={Boolean(state?.canRead || state?.canWrite)}
                                    disabled={locked}
                                    onChange={(e) => setFeatureFlag(item, "canRead", e.target.checked)}
                                    className="h-4 w-4 accent-quick-yellow disabled:cursor-not-allowed disabled:opacity-40"
                                    aria-label={`${catalogLabel(item, locale)} ${t("adminUsers.read")}`}
                                  />
                                </div>
                                <div className="flex justify-center">
                                  <input
                                    type="checkbox"
                                    checked={Boolean(state?.canWrite)}
                                    disabled={locked || !item.allowWrite}
                                    onChange={(e) => setFeatureFlag(item, "canWrite", e.target.checked)}
                                    className="h-4 w-4 accent-quick-yellow disabled:cursor-not-allowed disabled:opacity-40"
                                    aria-label={`${catalogLabel(item, locale)} ${t("adminUsers.write")}`}
                                  />
                                </div>
                              </li>
                            );
                          })}
                        </ul>
                      )}
                    </div>
                  </div>
                )}
              </div>

              <div className="flex justify-end gap-3 border-t border-ledger-rule px-5 py-4">
                <button
                  type="button"
                  onClick={closeForm}
                  disabled={isSubmitting}
                  className="btn-secondary disabled:opacity-40"
                >
                  {t("adminUsers.cancel")}
                </button>
                <button
                  type="submit"
                  disabled={!formValid || isSubmitting}
                  className="btn-primary disabled:opacity-40"
                >
                  {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                  {formMode === "create" ? t("adminUsers.create") : t("adminUsers.save")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {deleteTarget && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40 p-4"
          role="presentation"
          onClick={() => {
            if (!deleteMutation.isPending) setDeleteTarget(null);
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="admin-user-delete-title"
            className="w-full max-w-md rounded-[8px] border border-ledger-rule bg-white p-6 shadow-[0_16px_40px_rgba(28,27,25,0.18)]"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-4 flex items-start justify-between gap-3">
              <div>
                <h2
                  id="admin-user-delete-title"
                  className="font-serif text-xl text-ledger-ink"
                >
                  {t("adminUsers.deleteConfirmTitle")}
                </h2>
                <p className="mt-2 text-sm text-ledger-ink-2">
                  {t("adminUsers.deleteConfirmBody")
                    .replace(
                      "{name}",
                      [deleteTarget.firstName, deleteTarget.lastName].filter(Boolean).join(" ") ||
                        deleteTarget.email,
                    )
                    .replace("{email}", deleteTarget.email)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                disabled={deleteMutation.isPending}
                className="rounded-[4px] p-2 text-ledger-ink-2 transition hover:bg-ledger-paper hover:text-ledger-ink disabled:opacity-40"
                aria-label={t("adminUsers.cancel")}
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                disabled={deleteMutation.isPending}
                onClick={() => setDeleteTarget(null)}
                className="btn-secondary disabled:opacity-40"
              >
                {t("adminUsers.cancel")}
              </button>
              <button
                type="button"
                disabled={deleteMutation.isPending}
                onClick={() => deleteMutation.mutate(deleteTarget)}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#B91C1C] px-5 py-2.5 text-sm font-semibold text-[#F4F1E8] transition hover:bg-[#991B1B] disabled:opacity-40"
              >
                {deleteMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                {t("adminUsers.confirmDelete")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

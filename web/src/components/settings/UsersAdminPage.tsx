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
  UserCog,
  Users,
  X,
} from "lucide-react";
import {
  apiCreateAdminUser,
  apiListActiveClients,
  apiListAdminProfiles,
  apiListAdminUsers,
  apiResendAdminInvite,
  apiUpdateAdminUser,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { AdminUser, AssignableProfile } from "@/types/admin-users";

type FormMode = "create" | "edit" | null;

type UserFormState = {
  firstName: string;
  lastName: string;
  email: string;
  profileId: string;
  clientShortname: string;
};

const EMPTY_FORM: UserFormState = {
  firstName: "",
  lastName: "",
  email: "",
  profileId: "",
  clientShortname: "",
};

function profileLabel(profile: AssignableProfile, locale: string): string {
  return locale === "en" ? profile.displayNameEn : profile.displayNameEs;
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

export default function UsersAdminPage() {
  const { isAuthenticated, user, hasPermission } = useAuth();
  const { t, locale } = useTranslation();
  const router = useRouter();
  const queryClient = useQueryClient();

  const [formMode, setFormMode] = useState<FormMode>(null);
  const [editingUser, setEditingUser] = useState<AdminUser | null>(null);
  const [form, setForm] = useState<UserFormState>(EMPTY_FORM);
  const [feedback, setFeedback] = useState<{ type: "success" | "error" | "info"; text: string } | null>(
    null,
  );
  const [devCode, setDevCode] = useState<string | null>(null);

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

  const profiles = profilesQuery.data ?? [];
  const clients = clientsQuery.data ?? [];
  const users = usersQuery.data ?? [];

  const showClientField = isClientProfile(profiles, form.profileId);
  const selectedClient = clients.find((c) => c.shortName === form.clientShortname);

  const openCreate = useCallback(() => {
    setFormMode("create");
    setEditingUser(null);
    setForm(EMPTY_FORM);
    setDevCode(null);
    setFeedback(null);
  }, []);

  const openEdit = useCallback((record: AdminUser) => {
    setFormMode("edit");
    setEditingUser(record);
    setForm({
      firstName: record.firstName ?? "",
      lastName: record.lastName ?? "",
      email: record.email,
      profileId: record.profileId ? String(record.profileId) : "",
      clientShortname: record.clientShortname ?? "",
    });
    setDevCode(null);
    setFeedback(null);
  }, []);

  const closeForm = useCallback(() => {
    setFormMode(null);
    setEditingUser(null);
    setForm(EMPTY_FORM);
  }, []);

  const createMutation = useMutation({
    mutationFn: () =>
      apiCreateAdminUser(null, {
        email: form.email.trim(),
        firstName: form.firstName.trim(),
        lastName: form.lastName.trim(),
        profileId: Number(form.profileId),
        clientShortname: showClientField ? form.clientShortname : null,
      }),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      setFeedback({
        type: "success",
        text: result.inviteSent ? t("adminUsers.inviteSent") : t("adminUsers.createSuccess"),
      });
      if (result.devInviteCode) setDevCode(result.devInviteCode);
      if (result.warning) {
        setFeedback({ type: "info", text: result.warning });
      }
      closeForm();
    },
    onError: (err: Error) => {
      setFeedback({ type: "error", text: err.message });
    },
  });

  const updateMutation = useMutation({
    mutationFn: () => {
      if (!editingUser) throw new Error("No user selected");
      return apiUpdateAdminUser(null, editingUser.id, {
        firstName: form.firstName.trim(),
        lastName: form.lastName.trim(),
        profileId: Number(form.profileId),
        clientShortname: showClientField ? form.clientShortname : null,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      setFeedback({ type: "success", text: t("adminUsers.updateSuccess") });
      closeForm();
    },
    onError: (err: Error) => {
      setFeedback({ type: "error", text: err.message });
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
      setFeedback({ type: "success", text: t("adminUsers.inviteResent") });
      if (result.devInviteCode) setDevCode(result.devInviteCode);
    },
    onError: (err: Error) => {
      setFeedback({ type: "error", text: err.message });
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

  const isLoading = usersQuery.isLoading || profilesQuery.isLoading;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-medium text-quick-yellow">
            <UserCog className="h-3.5 w-3.5" />
            {t("sidebar.settings")}
          </div>
          <h1 className="font-display text-2xl font-bold text-white">{t("adminUsers.title")}</h1>
          <p className="mt-1 max-w-2xl text-sm text-quick-gray-light">{t("adminUsers.subtitle")}</p>
        </div>
        {!formMode && (
          <button type="button" onClick={openCreate} className="btn-primary shrink-0">
            <Plus className="h-4 w-4" />
            {t("adminUsers.createUser")}
          </button>
        )}
      </div>

      {feedback && (
        <div
          className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
            feedback.type === "error"
              ? "border-red-500/30 bg-red-500/10 text-red-200"
              : feedback.type === "info"
                ? "border-amber-500/30 bg-amber-500/10 text-amber-100"
                : "border-emerald-500/30 bg-emerald-500/10 text-emerald-100"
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

      {devCode && (
        <div className="rounded-xl border border-quick-yellow/30 bg-quick-yellow/10 px-4 py-3 text-sm text-quick-yellow">
          <p className="font-semibold">{t("adminUsers.devCode")}</p>
          <p className="mt-1 font-mono text-lg tracking-widest">{devCode}</p>
        </div>
      )}

      {formMode && (
        <div className="glass-card p-6">
          <div className="mb-5 flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white">
              {formMode === "create" ? t("adminUsers.createUser") : t("adminUsers.editUser")}
            </h2>
            <button
              type="button"
              onClick={closeForm}
              className="rounded-lg p-2 text-quick-gray-light transition hover:bg-white/5 hover:text-white"
              aria-label={t("adminUsers.cancel")}
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <form
            className="grid gap-4 sm:grid-cols-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (!formValid || isSubmitting) return;
              if (formMode === "create") createMutation.mutate();
              else updateMutation.mutate();
            }}
          >
            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-quick-gray-light">{t("adminUsers.firstName")}</span>
              <input
                type="text"
                value={form.firstName}
                onChange={(e) => setForm((prev) => ({ ...prev, firstName: e.target.value }))}
                className="w-full rounded-lg border border-white/10 bg-quick-black/50 px-3 py-2.5 text-sm text-white outline-none focus:border-quick-yellow/50"
                required
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-quick-gray-light">{t("adminUsers.lastName")}</span>
              <input
                type="text"
                value={form.lastName}
                onChange={(e) => setForm((prev) => ({ ...prev, lastName: e.target.value }))}
                className="w-full rounded-lg border border-white/10 bg-quick-black/50 px-3 py-2.5 text-sm text-white outline-none focus:border-quick-yellow/50"
                required
              />
            </label>

            <label className="block space-y-1.5 sm:col-span-2">
              <span className="text-xs font-medium text-quick-gray-light">{t("adminUsers.email")}</span>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm((prev) => ({ ...prev, email: e.target.value }))}
                disabled={formMode === "edit"}
                className="w-full rounded-lg border border-white/10 bg-quick-black/50 px-3 py-2.5 text-sm text-white outline-none focus:border-quick-yellow/50 disabled:opacity-60"
                required={formMode === "create"}
              />
            </label>

            <label className="block space-y-1.5 sm:col-span-2">
              <span className="text-xs font-medium text-quick-gray-light">{t("adminUsers.role")}</span>
              <select
                value={form.profileId}
                onChange={(e) =>
                  setForm((prev) => ({
                    ...prev,
                    profileId: e.target.value,
                    clientShortname: "",
                  }))
                }
                className="w-full rounded-lg border border-white/10 bg-quick-black/50 px-3 py-2.5 text-sm text-white outline-none focus:border-quick-yellow/50"
                required
              >
                <option value="">{t("adminUsers.selectRole")}</option>
                {profiles.map((profile) => (
                  <option key={profile.id} value={profile.id}>
                    {profileLabel(profile, locale)}
                  </option>
                ))}
              </select>
            </label>

            {showClientField && (
              <label className="block space-y-1.5 sm:col-span-2">
                <span className="text-xs font-medium text-quick-gray-light">
                  {t("adminUsers.client")} *
                </span>
                <select
                  value={form.clientShortname}
                  onChange={(e) => setForm((prev) => ({ ...prev, clientShortname: e.target.value }))}
                  className="w-full rounded-lg border border-white/10 bg-quick-black/50 px-3 py-2.5 text-sm text-white outline-none focus:border-quick-yellow/50"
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
                <p className="text-xs text-quick-gray-light">{t("adminUsers.clientHint")}</p>
                {selectedClient && selectedClient.dashboardCount === 0 && (
                  <p className="text-xs text-amber-300">{t("adminUsers.noDashboardsWarning")}</p>
                )}
              </label>
            )}

            <div className="flex gap-3 sm:col-span-2">
              <button type="submit" disabled={!formValid || isSubmitting} className="btn-primary">
                {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                {formMode === "create" ? t("adminUsers.create") : t("adminUsers.save")}
              </button>
              <button type="button" onClick={closeForm} className="btn-secondary">
                {t("adminUsers.cancel")}
              </button>
            </div>
          </form>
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
    </div>
  );
}

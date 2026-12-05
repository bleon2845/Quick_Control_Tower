"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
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
import {
  CLIENT_YMS_ALLOWED_FEATURE_KEYS,
  EMPTY_FORM,
  buildFeaturesPayload,
  featuresFromUser,
  isAnalystProfile,
  isClientViewerProfile,
  isClientProfile,
  toTitleCase,
  type FeatureDraft,
  type UserFormState,
} from "@/features/users/model/form";
import type { AdminUser, FeatureCatalogItem } from "@/types/admin-users";

export type FormMode = "create" | "edit" | null;
export type UserView = "all" | "company" | "client" | "invited";

export function useUsersAdmin() {
  const { isAuthenticated, user, hasPermission } = useAuth();
  const { t, locale } = useTranslation();
  const router = useRouter();
  const queryClient = useQueryClient();
  const canManage = hasPermission("users");

  const [formMode, setFormMode] = useState<FormMode>(null);
  const [editingUser, setEditingUser] = useState<AdminUser | null>(null);
  const [form, setForm] = useState<UserFormState>(EMPTY_FORM);
  const [activeModuleTab, setActiveModuleTab] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);
  const [devCode, setDevCode] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);
  const [resendTarget, setResendTarget] = useState<AdminUser | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [view, setView] = useState<UserView>("all");
  const [query, setQuery] = useState("");
  const [activeOnly, setActiveOnly] = useState(false);
  const [inactiveOnly, setInactiveOnly] = useState(false);

  useEffect(() => {
    if (user && !canManage) router.replace("/platform");
  }, [canManage, router, user]);

  const usersQuery = useQuery({ queryKey: ["admin-users"], queryFn: () => apiListAdminUsers(), enabled: Boolean(isAuthenticated && canManage) });
  const profilesQuery = useQuery({ queryKey: ["admin-profiles"], queryFn: () => apiListAdminProfiles(), enabled: Boolean(isAuthenticated && canManage) });
  const clientsQuery = useQuery({ queryKey: ["admin-clients"], queryFn: () => apiListActiveClients(), enabled: Boolean(isAuthenticated && canManage) });
  const featuresQuery = useQuery({ queryKey: ["admin-features"], queryFn: () => apiListAdminFeatures(), enabled: Boolean(isAuthenticated && canManage) });

  const profiles = useMemo(() => profilesQuery.data ?? [], [profilesQuery.data]);
  const clients = useMemo(() => clientsQuery.data ?? [], [clientsQuery.data]);
  const users = useMemo(() => usersQuery.data ?? [], [usersQuery.data]);
  const catalog = useMemo(() => featuresQuery.data ?? [], [featuresQuery.data]);
  const showClientField = isClientProfile(profiles, form.profileId);
  const analystProfile = isAnalystProfile(profiles, form.profileId);
  const clientViewerProfile = isClientViewerProfile(profiles, form.profileId);
  const showFeatureMatrix = analystProfile || clientViewerProfile;
  const featureCatalog = useMemo(() => {
    if (clientViewerProfile) {
      const allowed = new Set<string>(CLIENT_YMS_ALLOWED_FEATURE_KEYS);
      return catalog.filter((item) => item.pageKey === "yms" && allowed.has(item.featureKey));
    }
    return catalog;
  }, [catalog, clientViewerProfile]);

  const moduleTabs = useMemo(() => {
    const keys: string[] = [];
    for (const item of featureCatalog) if (!keys.includes(item.pageKey)) keys.push(item.pageKey);
    return keys;
  }, [featureCatalog]);

  useEffect(() => {
    if (!showFeatureMatrix) return;
    if (!activeModuleTab || !moduleTabs.includes(activeModuleTab)) setActiveModuleTab(moduleTabs[0] ?? "");
  }, [activeModuleTab, moduleTabs, showFeatureMatrix]);

  const closeForm = useCallback(() => {
    setFormMode(null);
    setEditingUser(null);
    setForm(EMPTY_FORM);
    setActiveModuleTab("");
  }, []);

  const openCreate = useCallback(() => {
    setFormMode("create");
    setEditingUser(null);
    setForm(EMPTY_FORM);
    setActiveModuleTab("");
    setDevCode(null);
    setFeedback(null);
    setDeleteTarget(null);
    setResendTarget(null);
  }, []);

  const openEdit = useCallback((record: AdminUser) => {
    const latest = users.find((row) => row.id === record.id) ?? record;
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
    setResendTarget(null);
  }, [catalog, users]);

  const setFeatureFlag = useCallback((item: FeatureCatalogItem, field: "canRead" | "canWrite", value: boolean) => {
    if (item.adminOnly) return;
    setForm((prev) => {
      const existing = prev.features.find((feature) => feature.pageKey === item.pageKey && feature.featureKey === item.featureKey);
      const next: FeatureDraft = existing
        ? { ...existing }
        : { pageKey: item.pageKey, featureKey: item.featureKey, canRead: false, canWrite: false };
      if (field === "canRead") {
        next.canRead = value;
        if (!value) next.canWrite = false;
      } else {
        next.canWrite = value && item.allowWrite;
        if (value) next.canRead = true;
      }
      const others = prev.features.filter((feature) => !(feature.pageKey === item.pageKey && feature.featureKey === item.featureKey));
      if (!next.canRead && !next.canWrite) return { ...prev, features: others };
      return { ...prev, features: [...others, next] };
    });
  }, []);

  const createMutation = useMutation({
    mutationFn: (payload: Parameters<typeof apiCreateAdminUser>[1]) => apiCreateAdminUser(null, payload),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      setFeedback({ type: "success", text: toTitleCase(result.inviteSent ? t("adminUsers.inviteSent") : t("adminUsers.createSuccess")) });
      if (result.devInviteCode) setDevCode(result.devInviteCode);
      if (result.warning) setFeedback({ type: "info", text: toTitleCase(result.warning) });
      closeForm();
    },
    onError: (error: Error) => setFeedback({ type: "error", text: toTitleCase(error.message) }),
  });

  const updateMutation = useMutation({
    mutationFn: (input: { userId: number; payload: Parameters<typeof apiUpdateAdminUser>[2] }) => apiUpdateAdminUser(null, input.userId, input.payload),
    onSuccess: async (updated) => {
      queryClient.setQueryData<AdminUser[]>(["admin-users"], (current) => current?.map((row) => (row.id === updated.id ? { ...row, ...updated } : row)));
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      await usersQuery.refetch();
      setFeedback({ type: "success", text: toTitleCase(t("adminUsers.updateSuccess")) });
      closeForm();
    },
    onError: (error: Error) => {
      setFeedback({ type: "error", text: toTitleCase(error.message.includes("Session expired") ? t("adminUsers.sessionExpired") : error.message) });
    },
  });

  const toggleActiveMutation = useMutation({
    mutationFn: ({ record, nextActive }: { record: AdminUser; nextActive: boolean }) => apiUpdateAdminUser(null, record.id, { isActive: nextActive }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
    onError: (error: Error) => setFeedback({ type: "error", text: error.message }),
  });

  const resendMutation = useMutation({
    mutationFn: (record: AdminUser) => apiResendAdminInvite(null, record.id),
    onSuccess: (result) => {
      setResendTarget(null);
      setFeedback({ type: "success", text: toTitleCase(t("adminUsers.inviteResent")) });
      if (result.devInviteCode) setDevCode(result.devInviteCode);
    },
    onError: (error: Error) => setFeedback({ type: "error", text: toTitleCase(error.message) }),
  });

  const deleteMutation = useMutation({
    mutationFn: (record: AdminUser) => apiDeleteAdminUser(null, record.id),
    onSuccess: async () => {
      setDeleteTarget(null);
      setSelectedId(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      await usersQuery.refetch();
      setFeedback({ type: "success", text: toTitleCase(t("adminUsers.deleteSuccess")) });
    },
    onError: (error: Error) => {
      setFeedback({ type: "error", text: toTitleCase(error.message.includes("Session expired") ? t("adminUsers.sessionExpired") : error.message) });
    },
  });

  const formValid = Boolean(form.firstName.trim() && form.lastName.trim() && form.profileId && (formMode !== "create" || form.email.trim()) && (!showClientField || form.clientShortname));

  function submitForm() {
    if (!formValid || createMutation.isPending || updateMutation.isPending) return;
    const features = buildFeaturesPayload(
      form.features,
      { analyst: analystProfile, clientViewer: clientViewerProfile },
      featureCatalog,
    );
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
  }

  const visibleUsers = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return users.filter((record) => {
      if (view === "company" && record.userType !== "company") return false;
      if (view === "client" && record.userType !== "client") return false;
      if (view === "invited" && record.lastLoginAt) return false;
      if (activeOnly && !inactiveOnly && !record.isActive) return false;
      if (inactiveOnly && !activeOnly && record.isActive) return false;
      if (!needle) return true;
      const profile = locale === "en" ? record.profileDisplayEn : record.profileDisplayEs;
      const haystack = [record.firstName, record.lastName, record.email, record.clientShortname, profile].filter(Boolean).join(" ").toLowerCase();
      return haystack.includes(needle);
    });
  }, [activeOnly, inactiveOnly, locale, query, users, view]);

  return {
    t,
    locale,
    user,
    canManage,
    usersQuery,
    profilesQuery,
    clientsQuery,
    featuresQuery,
    profiles,
    clients,
    users,
    catalog: featureCatalog,
    visibleUsers,
    form,
    setForm,
    formMode,
    editingUser,
    showClientField,
    showFeatureMatrix,
    moduleTabs,
    activeModuleTab,
    setActiveModuleTab,
    formValid,
    feedback,
    devCode,
    deleteTarget,
    setDeleteTarget,
    resendTarget,
    setResendTarget,
    selectedId,
    setSelectedId,
    view,
    setView,
    query,
    setQuery,
    activeOnly,
    setActiveOnly,
    inactiveOnly,
    setInactiveOnly,
    openCreate,
    openEdit,
    closeForm,
    setFeatureFlag,
    submitForm,
    isSubmitting: createMutation.isPending || updateMutation.isPending,
    toggleActiveMutation,
    resendMutation,
    deleteMutation,
  };
}

"use client";

import { useEffect } from "react";
import { Mail, Pencil, Plus, Trash2 } from "lucide-react";
import { Button } from "@/shared/ui/button";
import { Chip } from "@/shared/ui/chip";
import { DetailPanel } from "@/shared/ui/detail-panel";
import { Modal } from "@/shared/ui/modal";
import { PageHeader } from "@/shared/ui/page-header";
import { StatusBadge } from "@/shared/ui/status-badge";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { catalogLabel, displayName, formatUserDate, nameInitials } from "@/features/users/model/form";
import { useUsersAdmin, type UserView } from "@/features/users/hooks/use-users-admin";
import { UsersFormModal } from "@/features/users/components/UsersFormModal";
import type { AdminUser } from "@/types/admin-users";

const VIEWS: UserView[] = ["all", "company", "client", "invited"];

function viewKey(view: UserView): string {
  if (view === "all") return "adminUsers.viewAll";
  if (view === "company") return "adminUsers.viewCompany";
  if (view === "client") return "adminUsers.viewClient";
  return "adminUsers.viewInvited";
}

export default function UsersDesk() {
  const desk = useUsersAdmin();
  const { t, locale, user } = desk;
  const selected = desk.users.find((record) => record.id === desk.selectedId) ?? null;

  useEffect(() => {
    if (!user || !desk.canManage) return;
    if (!selected || desk.formMode || desk.deleteTarget || desk.resendTarget) return;
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      desk.setSelectedId(null);
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [desk, selected, user]);

  if (!user || !desk.canManage) return <BlockSkeleton />;

  const loading = desk.usersQuery.isLoading || desk.profilesQuery.isLoading || desk.featuresQuery.isLoading;
  const loadError = desk.usersQuery.error ?? desk.profilesQuery.error ?? desk.featuresQuery.error;
  const counts = {
    all: desk.users.length,
    company: desk.users.filter((record) => record.userType === "company").length,
    client: desk.users.filter((record) => record.userType === "client").length,
    invited: desk.users.filter((record) => !record.lastLoginAt).length,
  };

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("adminUsers.title")}
        subtitle={t("adminUsers.subtitle")}
        actions={<Button variant="primary" icon={<Plus className="h-[15px] w-[15px]" aria-hidden />} onClick={desk.openCreate}>{t("adminUsers.createUser")}</Button>}
      />
      {desk.feedback ? (
        <div className={`mb-3 rounded-lg border px-4 py-3 text-[13px] ${desk.feedback.type === "error" ? "cabina-error" : desk.feedback.type === "info" ? "cabina-tone-warn" : "cabina-tone-pos"}`} role="status">
          {desk.feedback.text}
        </div>
      ) : null}
      {desk.devCode ? (
        <div className="mb-3 rounded-lg border border-cabina-b2 bg-cabina-y-soft px-4 py-3 text-[13px] text-cabina-t1">
          <p className="font-semibold">{t("adminUsers.devCode")}</p>
          <p className="mt-1 font-mono text-[18px] tracking-widest">{desk.devCode}</p>
        </div>
      ) : null}
      {loadError ? (
        <ErrorState
          title={t("adminUsers.userList")}
          detail={loadError instanceof Error ? loadError.message : t("adminUsers.noPermission")}
          retryLabel={t("etlStatus.retry")}
          onRetry={() => {
            void desk.usersQuery.refetch();
            void desk.profilesQuery.refetch();
            void desk.featuresQuery.refetch();
          }}
        />
      ) : null}

      <div className="relative">
        <div className="mb-3 flex flex-wrap items-center gap-2" role="tablist" aria-label={t("adminUsers.userList")}>
          {VIEWS.map((item) => (
            <button
              key={item}
              type="button"
              role="tab"
              aria-selected={desk.view === item}
              onClick={() => desk.setView(item)}
              className={`h-[38px] border-b-2 px-3 text-[13px] font-medium ${cabinaFocus} ${desk.view === item ? "border-cabina-y text-cabina-t1" : "border-transparent text-cabina-t2"}`}
            >
              {t(viewKey(item))} <span className="font-mono text-[11px]">{counts[item]}</span>
            </button>
          ))}
        </div>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={desk.query}
            aria-label={t("adminUsers.search")}
            placeholder={t("adminUsers.search")}
            onChange={(event) => desk.setQuery(event.target.value)}
            className={`h-8 min-w-[16rem] flex-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`}
          />
          <Chip label={t("adminUsers.active")} selected={desk.activeOnly} onClick={() => desk.setActiveOnly((value) => !value)} />
          <Chip label={t("adminUsers.inactive")} selected={desk.inactiveOnly} onClick={() => desk.setInactiveOnly((value) => !value)} />
        </div>
        <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
          {loading ? <BlockSkeleton /> : null}
          {!loading && desk.visibleUsers.length === 0 ? <EmptyState title={t("adminUsers.emptyList")} detail={t("adminUsers.emptyNext")} /> : null}
          {desk.visibleUsers.length > 0 ? (
            <div className="max-h-[560px] overflow-auto">
              <table className="finance-cabina-table w-full border-collapse text-left text-[13px]">
                <thead>
                  <tr>
                    {[t("adminUsers.firstName"), t("adminUsers.email"), t("adminUsers.role"), t("adminUsers.userType"), t("adminUsers.client"), t("adminUsers.status"), t("adminUsers.lastLogin"), t("adminUsers.actions")].map((header) => (
                      <th key={header} className="h-9 whitespace-nowrap px-3 text-left text-[12px] font-semibold">{header}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {desk.visibleUsers.map((record) => (
                    <UserRow key={record.id} record={record} desk={desk} selected={record.id === desk.selectedId} />
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
        <DetailPanel open={selected != null} presentation="dock" title={selected ? displayName(selected) : ""} closeLabel={t("adminUsers.close")} onClose={() => desk.setSelectedId(null)}>
          {selected && user ? <UserDetail record={selected} selfId={user.id} desk={desk} /> : null}
        </DetailPanel>
      </div>

      <UsersFormModal desk={desk} />
      <Modal open={desk.deleteTarget != null} title={t("adminUsers.deleteConfirmTitle")} closeLabel={t("adminUsers.close")} onClose={() => { if (!desk.deleteMutation.isPending) desk.setDeleteTarget(null); }}>
        {desk.deleteTarget ? (
          <>
            <p className="text-[13px] text-cabina-t2">
              {t("adminUsers.deleteConfirmBody").replace("{name}", displayName(desk.deleteTarget)).replace("{email}", desk.deleteTarget.email)}
            </p>
            <div className="mt-6 flex justify-end gap-2">
              <Button variant="secondary" disabled={desk.deleteMutation.isPending} onClick={() => desk.setDeleteTarget(null)}>{t("adminUsers.cancel")}</Button>
              <Button variant="danger" busy={desk.deleteMutation.isPending} onClick={() => desk.deleteMutation.mutate(desk.deleteTarget!)}>{t("adminUsers.confirmDelete")}</Button>
            </div>
          </>
        ) : null}
      </Modal>
      <Modal open={desk.resendTarget != null} title={t("adminUsers.resendTitle")} closeLabel={t("adminUsers.close")} onClose={() => { if (!desk.resendMutation.isPending) desk.setResendTarget(null); }}>
        {desk.resendTarget ? (
          <>
            <p className="text-[13px] text-cabina-t2">{t("adminUsers.resendBody").replace("{email}", desk.resendTarget.email)}</p>
            <div className="mt-6 flex justify-end gap-2">
              <Button variant="secondary" disabled={desk.resendMutation.isPending} onClick={() => desk.setResendTarget(null)}>{t("adminUsers.cancel")}</Button>
              <Button variant="primary" busy={desk.resendMutation.isPending} onClick={() => desk.resendMutation.mutate(desk.resendTarget!)}>{t("adminUsers.resendInvite")}</Button>
            </div>
          </>
        ) : null}
      </Modal>
    </div>
  );
}

function UserRow({ record, desk, selected }: { record: AdminUser; desk: ReturnType<typeof useUsersAdmin>; selected: boolean }) {
  const { t, locale, user } = desk;
  const isSelf = record.id === user?.id;
  const profile = locale === "en" ? record.profileDisplayEn : record.profileDisplayEs;
  return (
    <tr className={`cursor-pointer border-b border-cabina-b1 last:border-0 ${selected ? "cabina-row-selected" : "hover:bg-cabina-s2"}`} onClick={() => desk.setSelectedId(record.id)}>
      <td className="h-11 whitespace-nowrap px-3 font-medium text-cabina-t1">
        <span className="mr-2 inline-grid h-6 w-6 place-items-center rounded-md bg-cabina-s3 text-[10px] font-semibold">{nameInitials(record)}</span>
        {displayName(record)}
        {isSelf ? <span className="ml-2 text-[12px] text-cabina-t2">({t("adminUsers.you")})</span> : null}
      </td>
      <td className="whitespace-nowrap px-3 font-mono text-[12px] text-cabina-t1">{record.email}</td>
      <td className="whitespace-nowrap px-3 text-cabina-t1">{profile ?? "—"}</td>
      <td className="whitespace-nowrap px-3"><StatusBadge label={record.userType === "client" ? t("adminUsers.typeClient") : t("adminUsers.typeCompany")} tone={record.userType === "client" ? "info" : "n"} /></td>
      <td className="whitespace-nowrap px-3 text-cabina-t1">{record.clientShortname ?? "—"}</td>
      <td className="whitespace-nowrap px-3"><StatusBadge label={record.isActive ? t("adminUsers.active") : t("adminUsers.inactive")} tone={record.isActive ? "pos" : "neg"} /></td>
      <td className="whitespace-nowrap px-3 text-cabina-t1">{record.lastLoginAt ? formatUserDate(record.lastLoginAt, locale) : t("adminUsers.pendingActivation")}</td>
      <td className="whitespace-nowrap px-3">
        <RowActions record={record} desk={desk} />
      </td>
    </tr>
  );
}

function RowActions({ record, desk }: { record: AdminUser; desk: ReturnType<typeof useUsersAdmin> }) {
  const { t, user } = desk;
  const isSelf = record.id === user?.id;
  return (
    <div className="flex flex-wrap gap-1" onClick={(event) => event.stopPropagation()}>
      <Button variant="secondary" icon={<Pencil className="h-[15px] w-[15px]" aria-hidden />} onClick={() => desk.openEdit(record)}>{t("adminUsers.edit")}</Button>
      {!record.lastLoginAt && record.isActive ? (
        <Button variant="secondary" icon={<Mail className="h-[15px] w-[15px]" aria-hidden />} onClick={() => desk.setResendTarget(record)}>{t("adminUsers.resendInvite")}</Button>
      ) : null}
      {!isSelf ? (
        <Button variant="ghost" disabled={desk.toggleActiveMutation.isPending} onClick={() => desk.toggleActiveMutation.mutate({ record, nextActive: !record.isActive })}>
          {record.isActive ? t("adminUsers.deactivate") : t("adminUsers.activate")}
        </Button>
      ) : null}
      {!isSelf ? (
        <Button variant="danger" icon={<Trash2 className="h-[15px] w-[15px]" aria-hidden />} onClick={() => desk.setDeleteTarget(record)}>{t("adminUsers.delete")}</Button>
      ) : null}
    </div>
  );
}

function UserDetail({ record, selfId, desk }: { record: AdminUser; selfId: number; desk: ReturnType<typeof useUsersAdmin> }) {
  const { t, locale, catalog } = desk;
  const profile = locale === "en" ? record.profileDisplayEn : record.profileDisplayEs;
  const granted = (record.features ?? []).filter((feature) => feature.canRead || feature.canWrite);
  const access = record.profileName === "company_admin"
    ? t("adminUsers.accessFull")
    : record.profileName === "client_viewer"
      ? t("adminUsers.accessClientKpi")
      : granted.length
        ? granted.map((feature) => {
            const item = catalog.find((entry) => entry.pageKey === feature.pageKey && entry.featureKey === feature.featureKey);
            return item ? catalogLabel(item, locale) : feature.featureKey;
          }).join(", ")
        : t("adminUsers.accessNone");
  return (
    <div className="space-y-3 text-[13px]">
      <p className="font-mono text-[12px] text-cabina-t2">{record.email}</p>
      <p><span className="text-cabina-t2">{t("adminUsers.role")}: </span>{profile ?? "—"}</p>
      <p><span className="text-cabina-t2">{t("adminUsers.client")}: </span>{record.clientShortname ?? "—"}</p>
      <p><span className="text-cabina-t2">{t("adminUsers.status")}: </span>{record.isActive ? t("adminUsers.active") : t("adminUsers.inactive")}</p>
      <p><span className="text-cabina-t2">{t("adminUsers.lastLogin")}: </span>{record.lastLoginAt ? formatUserDate(record.lastLoginAt, locale) : t("adminUsers.pendingActivation")}</p>
      <p><span className="text-cabina-t2">{t("adminUsers.access")}: </span>{access}</p>
      <RowActions record={record} desk={desk} />
      {record.id === selfId ? <p className="text-[12px] text-cabina-t2">{t("adminUsers.you")}</p> : null}
    </div>
  );
}

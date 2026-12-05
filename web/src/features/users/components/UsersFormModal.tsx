"use client";

import { Button } from "@/shared/ui/button";
import { Field, TextField } from "@/shared/ui/field";
import { Modal } from "@/shared/ui/modal";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { featuresForSelectedProfile, pageSectionLabel, catalogLabel, profileLabel } from "@/features/users/model/form";
import type { useUsersAdmin } from "@/features/users/hooks/use-users-admin";

type Desk = ReturnType<typeof useUsersAdmin>;

const selectClass = `h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`;

export function UsersFormModal({ desk }: { desk: Desk }) {
  const { t, locale, form, formMode, editingUser, profiles, clients, catalog, showClientField, showFeatureMatrix, moduleTabs, activeModuleTab } = desk;
  if (!formMode) return null;
  const selectedClient = clients.find((client) => client.shortName === form.clientShortname);
  const activeFeatures = catalog.filter((item) => item.pageKey === activeModuleTab);
  const granted = new Set(form.features.filter((feature) => feature.canRead || feature.canWrite).map((feature) => feature.pageKey));

  return (
    <Modal
      open
      panelClassName="max-w-3xl"
      title={formMode === "create" ? t("adminUsers.createUser") : t("adminUsers.editUser")}
      closeLabel={t("adminUsers.close")}
      onClose={() => {
        if (!desk.isSubmitting) desk.closeForm();
      }}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          desk.submitForm();
        }}
      >
        {editingUser ? <p className="mb-3 font-mono text-[12px] text-cabina-t2">{editingUser.email}</p> : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="user-first" label={t("adminUsers.firstName")} required>
            <TextField id="user-first" value={form.firstName} required onChange={(event) => desk.setForm((prev) => ({ ...prev, firstName: event.target.value }))} />
          </Field>
          <Field id="user-last" label={t("adminUsers.lastName")} required>
            <TextField id="user-last" value={form.lastName} required onChange={(event) => desk.setForm((prev) => ({ ...prev, lastName: event.target.value }))} />
          </Field>
          <div className="sm:col-span-2">
            <Field id="user-email" label={t("adminUsers.email")} required={formMode === "create"}>
              <TextField
                id="user-email"
                type="email"
                value={form.email}
                required={formMode === "create"}
                disabled={formMode === "edit"}
                onChange={(event) => desk.setForm((prev) => ({ ...prev, email: event.target.value }))}
              />
            </Field>
          </div>
          <div className="sm:col-span-2">
            <Field id="user-role" label={t("adminUsers.role")} hint={t("adminUsers.roleHint")} required>
              <select
                id="user-role"
                className={selectClass}
                value={form.profileId}
                required
                onChange={(event) =>
                  desk.setForm((prev) => ({
                    ...prev,
                    profileId: event.target.value,
                    clientShortname: "",
                    features: featuresForSelectedProfile(
                      profiles,
                      event.target.value,
                      prev.profileId,
                      prev.features,
                    ),
                  }))
                }
              >
                <option value="">{t("adminUsers.selectRole")}</option>
                {profiles.map((profile) => (
                  <option key={profile.id} value={profile.id}>{profileLabel(profile, locale)}</option>
                ))}
              </select>
            </Field>
          </div>
          {showClientField ? (
            <div className="sm:col-span-2">
              <Field id="user-client" label={t("adminUsers.client")} hint={t("adminUsers.clientHint")} required>
                <select
                  id="user-client"
                  className={selectClass}
                  value={form.clientShortname}
                  required
                  onChange={(event) => desk.setForm((prev) => ({ ...prev, clientShortname: event.target.value }))}
                >
                  <option value="">{t("adminUsers.selectClient")}</option>
                  {clients.map((client) => (
                    <option key={client.shortName} value={client.shortName}>
                      {client.shortName}
                      {client.name ? ` — ${client.name}` : ""}
                    </option>
                  ))}
                </select>
              </Field>
              {selectedClient && selectedClient.dashboardCount === 0 ? <p className="mt-1 text-[12px] text-cabina-warn">{t("adminUsers.noDashboardsWarning")}</p> : null}
            </div>
          ) : null}
        </div>

        {showFeatureMatrix ? (
          <div className="mt-4 overflow-hidden rounded-xl border border-cabina-b1">
            <div className="border-b border-cabina-b1 bg-cabina-s2 px-4 py-3">
              <h3 className="text-[13.5px] font-semibold text-cabina-t1">{t("adminUsers.featureMatrix")}</h3>
              <p className="mt-1 text-[12px] text-cabina-t2">{t("adminUsers.featureMatrixHint")}</p>
            </div>
            <div className="flex flex-wrap gap-1 border-b border-cabina-b1 p-2">
              {moduleTabs.map((pageKey) => (
                <button
                  key={pageKey}
                  type="button"
                  onClick={() => desk.setActiveModuleTab(pageKey)}
                  className={`h-8 rounded-lg px-3 text-[12.5px] font-medium ${cabinaFocus} ${pageKey === activeModuleTab ? "bg-cabina-y text-cabina-on-y" : "bg-cabina-s1 text-cabina-t2"}`}
                >
                  {pageSectionLabel(pageKey, locale)}
                  {granted.has(pageKey) ? <span className="ml-1 inline-block h-1.5 w-1.5 rounded-full bg-current" aria-hidden /> : null}
                </button>
              ))}
            </div>
            <div className="grid grid-cols-[minmax(0,1fr)_4.5rem_4.5rem] gap-x-2 border-b border-cabina-b1 px-4 py-2 text-[12px] font-semibold text-cabina-t2">
              <span>{t("adminUsers.feature")}</span>
              <span className="text-center">{t("adminUsers.read")}</span>
              <span className="text-center">{t("adminUsers.write")}</span>
            </div>
            {activeFeatures.length === 0 ? <p className="px-4 py-6 text-center text-[13px] text-cabina-t2">{t("adminUsers.featureMatrixHint")}</p> : (
              <ul>
                {activeFeatures.map((item) => {
                  const state = form.features.find((feature) => feature.pageKey === item.pageKey && feature.featureKey === item.featureKey);
                  return (
                    <li key={`${item.pageKey}.${item.featureKey}`} className={`grid grid-cols-[minmax(0,1fr)_4.5rem_4.5rem] items-center gap-x-2 border-b border-cabina-b1 px-4 py-3 text-[13px] last:border-0 ${item.adminOnly ? "opacity-70" : ""}`}>
                      <div>
                        <p className="font-medium text-cabina-t1">{catalogLabel(item, locale)}</p>
                        {item.adminOnly ? <p className="text-[11px] text-cabina-t2">{t("adminUsers.adminOnlyFeature")}</p> : null}
                      </div>
                      <div className="flex justify-center">
                        <input type="checkbox" className="h-4 w-4 accent-cabina-y" checked={Boolean(state?.canRead || state?.canWrite)} disabled={item.adminOnly} aria-label={`${catalogLabel(item, locale)} ${t("adminUsers.read")}`} onChange={(event) => desk.setFeatureFlag(item, "canRead", event.target.checked)} />
                      </div>
                      <div className="flex justify-center">
                        <input type="checkbox" className="h-4 w-4 accent-cabina-y" checked={Boolean(state?.canWrite)} disabled={item.adminOnly || !item.allowWrite} aria-label={`${catalogLabel(item, locale)} ${t("adminUsers.write")}`} onChange={(event) => desk.setFeatureFlag(item, "canWrite", event.target.checked)} />
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        ) : null}

        <div className="mt-6 flex justify-end gap-2">
          <Button variant="secondary" disabled={desk.isSubmitting} onClick={desk.closeForm}>{t("adminUsers.cancel")}</Button>
          <Button variant="primary" type="submit" busy={desk.isSubmitting} disabled={!desk.formValid}>{formMode === "create" ? t("adminUsers.create") : t("adminUsers.save")}</Button>
        </div>
      </form>
    </Modal>
  );
}

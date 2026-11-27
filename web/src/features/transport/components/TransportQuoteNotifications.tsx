"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiListFreightQuoteNotifications, apiSaveFreightQuoteNotification } from "@/lib/api";
import { PageHeader } from "@/shared/ui/page-header";
import { Button } from "@/shared/ui/button";
import { Field, TextField } from "@/shared/ui/field";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import type { FreightQuoteNotificationSetting } from "@/types/public-quotes";

function emailsAsText(setting: FreightQuoteNotificationSetting): string {
  return setting.recipients.join(", ");
}

export default function TransportQuoteNotifications() {
  const { t } = useTranslation();
  const { user, isLoading } = useAuth();
  const router = useRouter();
  const [settings, setSettings] = useState<FreightQuoteNotificationSetting[]>([]);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!isLoading && user?.userType === "client") router.replace("/platform");
  }, [isLoading, router, user]);

  useEffect(() => {
    if (isLoading || user?.userType === "client") return;
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    apiListFreightQuoteNotifications()
      .then((rows) => {
        if (cancelled) return;
        setSettings(rows);
        setDrafts(Object.fromEntries(rows.map((row) => [row.service_type, emailsAsText(row)])));
      })
      .catch((reason: unknown) => {
        if (!cancelled) setLoadError(reason instanceof Error ? reason.message : t("brokerage.quoteNotifications.loadError"));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isLoading, reloadKey, t, user]);

  async function save(serviceType: string) {
    if (saving || drafts[serviceType] === undefined) return;
    setSaving(serviceType);
    setSaved(null);
    setSaveError(null);
    const recipients = drafts[serviceType]
      .split(/[\s,;]+/)
      .map((item) => item.trim())
      .filter(Boolean);
    try {
      const rows = await apiSaveFreightQuoteNotification(serviceType, { recipients });
      setSettings(rows);
      setDrafts(Object.fromEntries(rows.map((row) => [row.service_type, emailsAsText(row)])));
      setSaved(serviceType);
    } catch (reason: unknown) {
      setSaveError(reason instanceof Error ? reason.message : t("brokerage.quoteNotifications.saveError"));
    } finally {
      setSaving(null);
    }
  }

  if (!isLoading && user?.userType === "client") return null;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader title={t("brokerage.quoteNotifications.title")} subtitle={t("brokerage.quoteNotifications.subtitle")} />
      {loadError ? (
        <ErrorState
          title={t("brokerage.quoteNotifications.loadError")}
          detail={loadError}
          retryLabel={t("brokerage.retry")}
          onRetry={() => setReloadKey((value) => value + 1)}
        />
      ) : null}
      {saveError ? (
        <div className="cabina-error mb-3 rounded-lg border px-4 py-3" role="alert">
          <p className="text-[13.5px] font-semibold">{t("brokerage.quoteNotifications.saveError")}</p>
          <p className="mt-1 text-[12.5px]">{saveError}</p>
        </div>
      ) : null}
      {loading ? <BlockSkeleton /> : null}
      {!loading && !loadError && settings.length === 0 ? (
        <EmptyState title={t("brokerage.quoteNotifications.empty")} detail={t("brokerage.quoteNotifications.emptyNext")} />
      ) : null}
      {!loading && !loadError && settings.length > 0 ? (
        <div className="grid gap-3">
          {settings.map((setting) => (
            <section key={setting.service_type} className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-5 shadow-card">
              <h2 className="text-[17px] font-semibold text-cabina-t1">{setting.service_type}</h2>
              <div className="mt-4">
                <Field id={`recipients-${setting.service_type}`} label={t("brokerage.quoteNotifications.recipients")} hint={t("brokerage.quoteNotifications.recipientsHint")}>
                  <TextField
                    id={`recipients-${setting.service_type}`}
                    type="text"
                    value={drafts[setting.service_type] ?? ""}
                    placeholder={t("brokerage.quoteNotifications.placeholder")}
                    onChange={(event) => setDrafts((current) => ({ ...current, [setting.service_type]: event.target.value }))}
                  />
                </Field>
              </div>
              <div className="mt-4 flex items-center gap-3">
                <Button variant="primary" busy={saving === setting.service_type} onClick={() => void save(setting.service_type)}>
                  {t("brokerage.quoteNotifications.save")}
                </Button>
                {saved === setting.service_type ? <span className="text-[12px] text-cabina-pos">{t("brokerage.quoteNotifications.saved")}</span> : null}
              </div>
            </section>
          ))}
        </div>
      ) : null}
    </div>
  );
}

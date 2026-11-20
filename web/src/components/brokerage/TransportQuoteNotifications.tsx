"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiListFreightQuoteNotifications, apiSaveFreightQuoteNotification } from "@/lib/api";
import type { FreightQuoteNotificationSetting } from "@/types/public-quotes";

const FIELD_CLASS =
  "w-full rounded-lg border border-ledger-rule bg-ledger-surface px-3 py-2.5 text-sm text-ledger-ink outline-none transition-colors placeholder:text-ledger-ink-3 focus:border-ledger-ink focus:ring-2 focus:ring-quick-yellow/40";

const SAVE_CLASS =
  "inline-flex items-center justify-center rounded-md bg-[#141414] px-5 py-2.5 text-sm font-semibold text-[#f4f1e8] transition hover:bg-black disabled:cursor-not-allowed disabled:bg-[#d9d4c8] disabled:text-[#1c1b19]";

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
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isLoading && user?.userType === "client") router.replace("/platform");
  }, [isLoading, router, user]);

  useEffect(() => {
    if (isLoading || user?.userType === "client") return;
    let cancelled = false;
    setLoading(true);
    apiListFreightQuoteNotifications()
      .then((rows) => {
        if (cancelled) return;
        setSettings(rows);
        setDrafts(Object.fromEntries(rows.map((row) => [row.service_type, emailsAsText(row)])));
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(reason instanceof Error ? reason.message : t("brokerage.quoteNotifications.loadError"));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isLoading, t, user]);

  async function save(serviceType: string) {
    if (saving || drafts[serviceType] === undefined) return;
    setSaving(serviceType);
    setSaved(null);
    setError(null);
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
      setError(reason instanceof Error ? reason.message : t("brokerage.quoteNotifications.saveError"));
    } finally {
      setSaving(null);
    }
  }

  if (!isLoading && user?.userType === "client") return null;

  return (
    <div className="w-full">
      <ModulePageHeader
        kicker={t("sidebar.brokerage")}
        title={t("brokerage.quoteNotifications.title")}
        subtitle={t("brokerage.quoteNotifications.subtitle")}
      />
      {error ? (
        <p className="mb-4 rounded-lg border border-ledger-neg bg-ledger-neg-bg px-4 py-3 text-sm text-ledger-neg" role="alert">
          {error}
        </p>
      ) : null}
      {loading ? (
        <div className="flex min-h-24 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
        </div>
      ) : (
        <div className="grid gap-4">
          {settings.map((setting) => (
            <section key={setting.service_type} className="rounded-xl border border-ledger-rule bg-ledger-surface p-5">
              <h2 className="font-serif text-2xl text-ledger-ink">{setting.service_type}</h2>
              <label className="mt-4 block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
                {t("brokerage.quoteNotifications.recipients")}
                <input
                  type="text"
                  value={drafts[setting.service_type] ?? ""}
                  placeholder="name@quick.us, other@quick.us"
                  className={`${FIELD_CLASS} mt-1.5`}
                  onChange={(event) =>
                    setDrafts((current) => ({ ...current, [setting.service_type]: event.target.value }))
                  }
                />
                <span className="mt-1.5 block text-xs font-normal normal-case tracking-normal text-ledger-ink-3">
                  {t("brokerage.quoteNotifications.recipientsHint")}
                </span>
              </label>
              <div className="mt-4 flex items-center gap-3">
                <button
                  type="button"
                  className={SAVE_CLASS}
                  disabled={saving === setting.service_type}
                  onClick={() => void save(setting.service_type)}
                >
                  {saving === setting.service_type ? "…" : t("brokerage.quoteNotifications.save")}
                </button>
                {saved === setting.service_type ? (
                  <span className="text-sm text-ledger-ink-2">{t("brokerage.quoteNotifications.saved")}</span>
                ) : null}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}

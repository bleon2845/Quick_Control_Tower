"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useReportWebVitals } from "next/web-vitals";
import { LANGUAGE_CHANGE_EVENT, useTranslation } from "@/i18n/LanguageProvider";
import { routeLocale } from "@/i18n/public-routes";
import type { Locale } from "@/i18n/translations";
import { CONSENT_KEY, browserRequestsNoAnalytics, deleteMeasurementCookies, readStoredConsent, writeStoredConsent, type StoredConsent } from "@/features/landing/analytics/consent";
import { measurementConfig } from "@/features/landing/analytics/config";
import {
  allowMeasurement,
  denyMeasurement,
  installLeaveGuard,
  pageFields,
  setAnalyticsAllowed,
  setMeasurementDisabled,
  track,
  trackLanguageChange,
} from "@/features/landing/analytics/events";
import { flushVitals, noteVital, stopVitals } from "@/features/landing/analytics/vitals";
import { AnalyticsNotice } from "@/features/landing/components/AnalyticsNotice";

type Consent = StoredConsent | "unknown";

interface AnalyticsContextValue {
  configured: boolean;
  privacyUrl: string;
  gpc: boolean;
  noticeOpen: boolean;
  openNotice: () => void;
}

const AnalyticsContext = createContext<AnalyticsContextValue>({
  configured: false,
  privacyUrl: "",
  gpc: false,
  noticeOpen: false,
  openNotice: () => undefined,
});

// The env values are fixed at build time. One object keeps the consent effect
// from reading storage again on every render and wiping an in-memory choice.
const CONFIG = measurementConfig();

export function useAnalyticsNotice() {
  return useContext(AnalyticsContext);
}

export function AnalyticsProvider({ children }: { children: React.ReactNode }) {
  const { locale } = useTranslation();
  const config = CONFIG;
  const [ready, setReady] = useState(false);
  const [consent, setConsent] = useState<Consent>("unknown");
  const [gpc, setGpc] = useState(false);
  const [forced, setForced] = useState(false);
  const grantedRef = useRef(false);
  const blockedView = useRef<string | null>(null);
  const sentView = useRef<string | null>(null);
  const reportVital = useCallback((metric: { id: string; name: string; value: number; rating: string }) => {
    if (!measurementConfig()) return;
    noteVital(metric, grantedRef.current);
  }, []);

  useReportWebVitals(reportVital);

  useEffect(() => {
    const privacy = browserRequestsNoAnalytics();
    setGpc(privacy);
    setConsent(privacy ? "denied" : (readStoredConsent() ?? "unknown"));
    setReady(true);
    const onStorage = (event: StorageEvent) => {
      // A null key means that the other tab cleared all of its storage.
      if ((event.key !== null && event.key !== CONSENT_KEY) || browserRequestsNoAnalytics()) return;
      const next = readStoredConsent() ?? "unknown";
      if (next !== "granted" && config) {
        denyMeasurement();
        deleteMeasurementCookies();
        stopVitals();
      }
      setConsent(next);
    };
    const onLanguage = (event: Event) => {
      const detail = (event as CustomEvent<{ from: Locale; to: Locale }>).detail;
      if (!detail || detail.from === detail.to) return;
      trackLanguageChange(detail.from, detail.to);
    };
    window.addEventListener("storage", onStorage);
    window.addEventListener(LANGUAGE_CHANGE_EVENT, onLanguage);
    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener(LANGUAGE_CHANGE_EVENT, onLanguage);
      // Interactions on other pages must not count as landing metrics.
      if (routeLocale(window.location.pathname) === null) stopVitals();
    };
  }, [config]);

  useEffect(() => {
    if (!ready || !config) return;
    grantedRef.current = consent === "granted" && !gpc;
    if (!grantedRef.current) {
      denyMeasurement();
      deleteMeasurementCookies();
      if (consent === "denied" || gpc) stopVitals();
      return;
    }
    setAnalyticsAllowed(true);
    setMeasurementDisabled(config.id, false);
    installLeaveGuard();
    allowMeasurement(routeLocale(window.location.pathname) ?? locale);
    flushVitals();
  }, [ready, consent, gpc, locale, config]);

  useEffect(() => {
    if (!ready || !config) return;
    const pathLocale = routeLocale(window.location.pathname);
    if (!pathLocale) return;
    const key = window.location.pathname;
    if (consent !== "granted" || gpc) {
      blockedView.current = key;
      return;
    }
    if (blockedView.current === key || sentView.current === key) return;
    blockedView.current = null;
    const fields = pageFields(pathLocale);
    track({
      name: "page_view",
      params: { ...fields, language: pathLocale },
    }, pathLocale);
    sentView.current = key;
  }, [ready, consent, gpc, locale, config]);

  const noticeOpen = Boolean(config) && ready && (forced || (!gpc && consent === "unknown"));

  const finish = (next: StoredConsent | null) => {
    if (next) {
      writeStoredConsent(next);
      setConsent(next);
    }
    setForced(false);
    window.requestAnimationFrame(() => document.getElementById("qct-analytics-choices")?.focus());
  };

  const value: AnalyticsContextValue = {
    configured: Boolean(config),
    privacyUrl: config?.privacyUrl ?? "",
    gpc,
    noticeOpen,
    openNotice: () => {
      setForced(true);
      window.requestAnimationFrame(() => {
        document.querySelector<HTMLElement>("[data-analytics-notice] button")?.focus();
      });
    },
  };

  return (
    <AnalyticsContext.Provider value={value}>
      {children}
      {noticeOpen && config ? (
        <AnalyticsNotice
          gpc={gpc}
          privacyUrl={config.privacyUrl}
          onAccept={() => finish("granted")}
          onDecline={() => finish("denied")}
          onClose={() => finish(null)}
        />
      ) : null}
    </AnalyticsContext.Provider>
  );
}

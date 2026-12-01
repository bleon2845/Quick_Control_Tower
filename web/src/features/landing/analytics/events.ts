import { routeLocale } from "@/i18n/public-routes";
import type { Locale } from "@/i18n/translations";
import { translations } from "@/i18n/translations";
import { cleanPageLocation, cleanReferrer } from "@/features/landing/analytics/clean";
import { measurementConfig } from "@/features/landing/analytics/config";

type Gtag = (...args: unknown[]) => void;

declare global {
  interface Navigator {
    globalPrivacyControl?: boolean;
  }
  interface Window {
    dataLayer?: unknown[];
    gtag?: Gtag;
  }
}

export type AnalyticsLanguage = Locale;
export type ServiceEventName = "local" | "ftl" | "ltl" | "drayage" | "cross_border" | "warehousing";
export type ServiceSource = "local" | "ftl" | "ltl" | "dray" | "cross" | "warehouse";

const SERVICE_NAME: Record<ServiceSource, ServiceEventName> = {
  local: "local",
  ftl: "ftl",
  ltl: "ltl",
  dray: "drayage",
  cross: "cross_border",
  warehouse: "warehousing",
};

export type AnalyticsEvent =
  | { name: "page_view"; params: { page_location: string; page_referrer: string; page_title: string; language: AnalyticsLanguage } }
  | { name: "quote_open"; params: { placement: "header" | "floating"; language: AnalyticsLanguage } }
  | { name: "service_select"; params: { service: ServiceEventName; placement: "hero" | "map" | "footer"; language: AnalyticsLanguage } }
  | { name: "language_change"; params: { from_language: AnalyticsLanguage; to_language: AnalyticsLanguage } }
  | { name: "outbound_click"; params: { destination: "about" | "contact" | "carriers" | "terms"; language: AnalyticsLanguage } }
  | { name: "web_vital"; params: { metric_name: "LCP" | "INP" | "CLS" | "TTFB"; metric_value: number; metric_rating: string; language: AnalyticsLanguage; metric_update?: true } };

/** Language of the URL this document was loaded from, or null outside the landing. */
export function documentLanguage(): AnalyticsLanguage | null {
  const entry = performance.getEntriesByType("navigation")[0];
  return entry ? routeLocale(new URL(entry.name).pathname) : null;
}

let allowed = false;
let scriptStarted = false;

export function setAnalyticsAllowed(value: boolean) {
  allowed = value;
}

export function pageFields(language: AnalyticsLanguage) {
  return {
    page_location: cleanPageLocation(window.location.href),
    page_referrer: cleanReferrer(document.referrer),
    page_title: translations[language].meta.title,
  };
}

function disableFlag(id: string) {
  return `ga-disable-${id}`;
}

function measurementWindow(): Record<string, boolean> {
  return window as unknown as Record<string, boolean>;
}

export function setMeasurementDisabled(id: string, disabled: boolean) {
  measurementWindow()[disableFlag(id)] = disabled;
}

export function measurementDisabled(id: string) {
  return measurementWindow()[disableFlag(id)] === true;
}

function canSend() {
  const config = measurementConfig();
  if (!config || !allowed || measurementDisabled(config.id)) return null;
  if (routeLocale(window.location.pathname) === null) return null;
  // Other pages do not allow Google in their CSP, and it stays in place
  // until the next full page load.
  if (documentLanguage() === null) return null;
  return config;
}

export function ensureMeasurement(language: AnalyticsLanguage) {
  const config = canSend();
  if (!config || scriptStarted) return config;
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function gtag() {
    // Google's script only reads commands pushed as an Arguments object.
    window.dataLayer?.push(arguments);
  };
  const fields = pageFields(language);
  window.gtag("consent", "default", {
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
    analytics_storage: "denied",
  });
  window.gtag("consent", "update", { analytics_storage: "granted" });
  const script = document.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(config.id)}`;
  script.onerror = () => undefined;
  document.head.appendChild(script);
  scriptStarted = true;
  window.gtag("js", new Date());
  window.gtag("config", config.id, {
    send_page_view: false,
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
    cookie_domain: "none",
    cookie_prefix: "qct",
    page_location: fields.page_location,
    page_referrer: fields.page_referrer,
    page_title: fields.page_title,
  });
  return config;
}

export function track(event: AnalyticsEvent, language: AnalyticsLanguage): boolean {
  try {
    const config = canSend();
    if (!config) return false;
    ensureMeasurement(language);
    const fields = pageFields(language);
    window.gtag?.("set", fields);
    window.gtag?.("event", event.name, event.params);
    return true;
  } catch {
    // A blocked script must not break the page.
    return false;
  }
}

export function denyMeasurement() {
  const config = measurementConfig();
  if (!config) return;
  allowed = false;
  setMeasurementDisabled(config.id, true);
  try {
    window.gtag?.("consent", "update", { analytics_storage: "denied" });
  } catch {
    // The disable flag already stops further hits.
  }
}

export function allowMeasurement(language: AnalyticsLanguage) {
  const config = measurementConfig();
  if (!config) return;
  setMeasurementDisabled(config.id, false);
  setAnalyticsAllowed(true);
  ensureMeasurement(language);
}

let guardInstalled = false;

export function installLeaveGuard() {
  const config = measurementConfig();
  if (!config || guardInstalled) return;
  guardInstalled = true;
  const push = history.pushState.bind(history);
  const replace = history.replaceState.bind(history);
  const wrap = (original: typeof history.pushState): typeof history.pushState => function (data, unused, url) {
    if (url != null) {
      try {
        const next = new URL(String(url), window.location.href);
        if (routeLocale(next.pathname) === null) setMeasurementDisabled(config.id, true);
      } catch {
        // Keep the current flag when the URL cannot be read.
      }
    }
    return original(data, unused, url);
  };
  history.pushState = wrap(push);
  history.replaceState = wrap(replace);
  window.addEventListener("popstate", () => {
    const onPublic = routeLocale(window.location.pathname) !== null;
    if (!onPublic) {
      setMeasurementDisabled(config.id, true);
      return;
    }
    if (allowed) setMeasurementDisabled(config.id, false);
  }, true);
}

export function trackQuoteOpen(placement: "header" | "floating", language: AnalyticsLanguage) {
  track({ name: "quote_open", params: { placement, language } }, language);
}

export function trackServiceSelect(service: ServiceSource, placement: "hero" | "map" | "footer", language: AnalyticsLanguage) {
  track({
    name: "service_select",
    params: { service: SERVICE_NAME[service], placement, language },
  }, language);
}

export function trackLanguageChange(from: AnalyticsLanguage, to: AnalyticsLanguage) {
  track({ name: "language_change", params: { from_language: from, to_language: to } }, to);
}

export function trackOutbound(destination: "about" | "contact" | "carriers" | "terms", language: AnalyticsLanguage) {
  track({ name: "outbound_click", params: { destination, language } }, language);
}

export function activeLanguage(): AnalyticsLanguage {
  return document.documentElement.lang === "es" ? "es" : "en";
}

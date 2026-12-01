const CONSENT_KEY = "qct-analytics-consent-v1";

export type StoredConsent = "granted" | "denied";

export function browserRequestsNoAnalytics(): boolean {
  return typeof navigator !== "undefined" && navigator.globalPrivacyControl === true;
}

export function readStoredConsent(): StoredConsent | null {
  try {
    const value = localStorage.getItem(CONSENT_KEY);
    return value === "granted" || value === "denied" ? value : null;
  } catch {
    return null;
  }
}

export function writeStoredConsent(value: StoredConsent) {
  try {
    localStorage.setItem(CONSENT_KEY, value);
  } catch {
    // The choice lasts for this view only.
  }
}

export function deleteMeasurementCookies() {
  const names = document.cookie
    .split(";")
    .map((part) => part.split("=")[0]?.trim() ?? "")
    .filter((name) => name.startsWith("qct_ga"));
  const host = window.location.hostname;
  const onTower = host === "tower.quick.us" || host.endsWith(".tower.quick.us");
  for (const name of names) {
    document.cookie = `${name}=; Max-Age=0; path=/`;
    if (onTower) {
      document.cookie = `${name}=; Max-Age=0; path=/; domain=${host}`;
      document.cookie = `${name}=; Max-Age=0; path=/; domain=tower.quick.us`;
    }
  }
}

export { CONSENT_KEY };

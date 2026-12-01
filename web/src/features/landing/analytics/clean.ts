const UTM_KEYS = ["utm_source", "utm_medium", "utm_campaign"] as const;
const UTM_VALUE = /^[A-Za-z0-9_.-]{1,50}$/;

export function cleanPageLocation(href: string): string {
  const url = new URL(href);
  const kept = new URLSearchParams();
  for (const key of UTM_KEYS) {
    const value = url.searchParams.get(key);
    if (value && UTM_VALUE.test(value)) kept.set(key, value);
  }
  const query = kept.toString();
  return `${url.origin}${url.pathname}${query ? `?${query}` : ""}`;
}

export function cleanReferrer(referrer: string): string {
  if (!referrer) return "";
  try {
    const url = new URL(referrer);
    if (url.protocol !== "http:" && url.protocol !== "https:") return "";
    return url.origin;
  } catch {
    return "";
  }
}

import type { AuthUser, UserFeatureAccess } from "@/lib/api";

export function canAccessHref(
  user: AuthUser | null | undefined,
  href: string,
  options?: { write?: boolean; exact?: boolean },
): boolean {
  if (!user) return false;
  const features = user.features;
  if (!features) return user.profile?.name === "company_admin";
  if (features.fullAccess) return true;

  const path = href.replace(/\/$/, "") || "/";
  const write = Boolean(options?.write);
  const exact = Boolean(options?.exact);
  const items = features.items ?? [];

  return items.some((item) => {
    const itemHref = (item.href || "").replace(/\/$/, "");
    if (!itemHref) return false;
    const matched = exact
      ? path === itemHref
      : path === itemHref || path.startsWith(`${itemHref}/`);
    if (!matched) return false;
    if (write) return Boolean(item.canWrite);
    return Boolean(item.canRead || item.canWrite);
  });
}

export function canAccessFeature(
  user: AuthUser | null | undefined,
  pageKey: string,
  featureKey: string,
  options?: { write?: boolean },
): boolean {
  if (!user) return false;
  const features = user.features;
  if (!features) return user.profile?.name === "company_admin";
  if (features.fullAccess) return true;

  const write = Boolean(options?.write);
  return (features.items ?? []).some((item) => {
    if (item.pageKey !== pageKey || item.featureKey !== featureKey) return false;
    if (write) return Boolean(item.canWrite);
    return Boolean(item.canRead || item.canWrite);
  });
}

export function summarizeFeatureAccess(
  features: UserFeatureAccess[] | undefined,
  locale: string,
): string {
  if (!features || features.length === 0) return "";
  return features
    .filter((f) => f.canRead || f.canWrite)
    .map((f) => {
      const label = `${f.pageKey}.${f.featureKey}`;
      const mode = f.canWrite ? (locale === "en" ? "W" : "E") : locale === "en" ? "R" : "V";
      return `${label}:${mode}`;
    })
    .join(", ");
}

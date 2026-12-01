import type { AdminUser, AssignableProfile, FeatureAccess, FeatureCatalogItem } from "@/types/admin-users";

export type FeatureDraft = {
  pageKey: string;
  featureKey: string;
  canRead: boolean;
  canWrite: boolean;
};

export type UserFormState = {
  firstName: string;
  lastName: string;
  email: string;
  profileId: string;
  clientShortname: string;
  features: FeatureDraft[];
};

export const EMPTY_FORM: UserFormState = {
  firstName: "",
  lastName: "",
  email: "",
  profileId: "",
  clientShortname: "",
  features: [],
};

const PAGE_SECTION_LABELS: Record<string, { es: string; en: string }> = {
  brokerage: { es: "Brokerage", en: "Brokerage" },
  commercial: { es: "Commercial", en: "Commercial" },
  customer_kpi: { es: "Customer KPI", en: "Customer KPI" },
  finances: { es: "Finances", en: "Finances" },
  warehouse: { es: "Warehouse", en: "Warehouse" },
  rates: { es: "Rates", en: "Rates" },
  settings: { es: "Settings", en: "Settings" },
};

export function profileLabel(profile: AssignableProfile, locale: string): string {
  return locale === "en" ? profile.displayNameEn : profile.displayNameEs;
}

export function catalogLabel(item: FeatureCatalogItem, locale: string): string {
  return locale === "en" ? item.labelEn : item.labelEs;
}

export function pageSectionLabel(pageKey: string, locale: string): string {
  const meta = PAGE_SECTION_LABELS[pageKey];
  if (!meta) return pageKey.replace(/_/g, " ");
  return locale === "en" ? meta.en : meta.es;
}

export function formatUserDate(value: string | null, locale: string): string {
  if (!value) return "";
  try {
    return new Intl.DateTimeFormat(locale === "en" ? "en-US" : "es-CO", {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(value));
  } catch {
    return value;
  }
}

export function isClientProfile(profiles: AssignableProfile[], profileId: string): boolean {
  return profiles.find((profile) => String(profile.id) === profileId)?.name === "client_viewer";
}

export function isAnalystProfile(profiles: AssignableProfile[], profileId: string): boolean {
  return profiles.find((profile) => String(profile.id) === profileId)?.name === "company_analyst";
}

export function featuresFromUser(record: AdminUser, catalog: FeatureCatalogItem[] = []): FeatureDraft[] {
  const adminOnlyKeys = new Set(catalog.filter((item) => item.adminOnly).map((item) => `${item.pageKey}::${item.featureKey}`));
  return (record.features ?? [])
    .filter((feature) => feature.canRead || feature.canWrite)
    .filter((feature) => !adminOnlyKeys.has(`${feature.pageKey}::${feature.featureKey}`))
    .map((feature) => ({
      pageKey: feature.pageKey,
      featureKey: feature.featureKey,
      canRead: Boolean(feature.canRead || feature.canWrite),
      canWrite: Boolean(feature.canWrite),
    }));
}

export function toTitleCase(value: string): string {
  return value.replace(/\S+/g, (word) => (word.length <= 1 ? word.toUpperCase() : word.charAt(0).toUpperCase() + word.slice(1)));
}

export function buildFeaturesPayload(draft: FeatureDraft[], analyst: boolean, catalog: FeatureCatalogItem[]): FeatureAccess[] {
  if (!analyst) return [];
  const adminOnlyKeys = new Set(catalog.filter((item) => item.adminOnly).map((item) => `${item.pageKey}::${item.featureKey}`));
  return draft
    .filter((feature) => (feature.canRead || feature.canWrite) && !adminOnlyKeys.has(`${feature.pageKey}::${feature.featureKey}`))
    .map((feature) => ({
      pageKey: feature.pageKey,
      featureKey: feature.featureKey,
      canRead: feature.canRead || feature.canWrite,
      canWrite: feature.canWrite,
    }));
}

export function displayName(record: AdminUser): string {
  return [record.firstName, record.lastName].filter(Boolean).join(" ") || record.email;
}

export function nameInitials(record: AdminUser): string {
  const letters = `${record.firstName?.[0] ?? ""}${record.lastName?.[0] ?? ""}`;
  return (letters || record.email.slice(0, 2)).toUpperCase();
}

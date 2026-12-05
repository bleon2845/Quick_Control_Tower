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

/** Whitelist YMS assignable to client_viewer (single source of truth). */
export const CLIENT_YMS_ALLOWED_FEATURE_KEYS = [
  "view_board",
  "create_request",
  "update_driver",
  "cancel",
] as const;

export type ClientYmsFeatureKey = (typeof CLIENT_YMS_ALLOWED_FEATURE_KEYS)[number];

const PAGE_SECTION_LABELS: Record<string, { es: string; en: string }> = {
  brokerage: { es: "Brokerage", en: "Brokerage" },
  commercial: { es: "Commercial", en: "Commercial" },
  customer_kpi: { es: "Customer KPI", en: "Customer KPI" },
  finances: { es: "Finances", en: "Finances" },
  yms: { es: "Yard & Docks", en: "Yard & Docks" },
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

export function isClientViewerProfile(profiles: AssignableProfile[], profileId: string): boolean {
  return profiles.find((profile) => String(profile.id) === profileId)?.name === "client_viewer";
}

export function isClientYmsFeature(pageKey: string, featureKey: string): boolean {
  return (
    pageKey === "yms" &&
    (CLIENT_YMS_ALLOWED_FEATURE_KEYS as readonly string[]).includes(featureKey)
  );
}

/** Defaults when creating or switching to client_viewer. Does not drag prior-role grants. */
export function clientYmsDefaultDrafts(): FeatureDraft[] {
  return [
    { pageKey: "yms", featureKey: "view_board", canRead: true, canWrite: false },
    { pageKey: "yms", featureKey: "create_request", canRead: true, canWrite: true },
    { pageKey: "yms", featureKey: "update_driver", canRead: true, canWrite: true },
    { pageKey: "yms", featureKey: "cancel", canRead: false, canWrite: false },
  ];
}

/** Features draft after a profile change in the users form. */
export function featuresForSelectedProfile(
  profiles: AssignableProfile[],
  nextProfileId: string,
  previousProfileId: string,
  previousFeatures: FeatureDraft[],
): FeatureDraft[] {
  if (isClientViewerProfile(profiles, nextProfileId)) {
    return clientYmsDefaultDrafts();
  }
  if (isAnalystProfile(profiles, nextProfileId)) {
    return isAnalystProfile(profiles, previousProfileId) ? previousFeatures : [];
  }
  return [];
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

export function buildFeaturesPayload(
  draft: FeatureDraft[],
  options: { analyst: boolean; clientViewer: boolean },
  catalog: FeatureCatalogItem[],
): FeatureAccess[] {
  if (!options.analyst && !options.clientViewer) return [];
  const adminOnlyKeys = new Set(catalog.filter((item) => item.adminOnly).map((item) => `${item.pageKey}::${item.featureKey}`));
  if (options.clientViewer) {
    return catalog
      .filter((item) => isClientYmsFeature(item.pageKey, item.featureKey))
      .map((item) => {
        const state = draft.find((feature) => feature.pageKey === item.pageKey && feature.featureKey === item.featureKey);
        return {
          pageKey: item.pageKey,
          featureKey: item.featureKey,
          canRead: Boolean(state?.canRead || state?.canWrite),
          canWrite: Boolean(state?.canWrite && item.allowWrite),
        };
      });
  }
  return draft
    .filter((feature) => {
      const key = `${feature.pageKey}::${feature.featureKey}`;
      if (adminOnlyKeys.has(key)) return false;
      return feature.canRead || feature.canWrite;
    })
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

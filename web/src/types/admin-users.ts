export interface AssignableProfile {
  id: number;
  name: string;
  displayNameEs: string;
  displayNameEn: string;
  userTypeScope: string;
}

export interface ActiveClientOption {
  shortName: string;
  name: string | null;
  dashboardCount: number;
}

export interface FeatureAccess {
  pageKey: string;
  featureKey: string;
  canRead: boolean;
  canWrite: boolean;
  href?: string | null;
}

export interface FeatureCatalogItem {
  pageKey: string;
  featureKey: string;
  labelEs: string;
  labelEn: string;
  href: string;
  sortOrder: number;
  allowWrite: boolean;
  adminOnly: boolean;
}

export interface AdminUser {
  id: number;
  email: string;
  firstName: string | null;
  lastName: string | null;
  userType: "company" | "client";
  clientShortname: string | null;
  isActive: boolean;
  profileId: number | null;
  profileName: string | null;
  profileDisplayEs: string | null;
  profileDisplayEn: string | null;
  lastLoginAt: string | null;
  createdAt: string | null;
  features?: FeatureAccess[];
}

export interface CreateAdminUserPayload {
  email: string;
  firstName: string;
  lastName: string;
  profileId: number;
  clientShortname?: string | null;
  features?: FeatureAccess[] | null;
}

export interface UpdateAdminUserPayload {
  firstName?: string;
  lastName?: string;
  profileId?: number;
  clientShortname?: string | null;
  isActive?: boolean;
  features?: FeatureAccess[] | null;
}

export interface CreateAdminUserResult {
  user: AdminUser;
  message: string;
  inviteSent: boolean;
  devInviteCode?: string | null;
  warning?: string | null;
}

export interface ResendInviteResult {
  message: string;
  inviteSent: boolean;
  devInviteCode?: string | null;
}

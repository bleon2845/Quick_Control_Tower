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
}

export interface CreateAdminUserPayload {
  email: string;
  firstName: string;
  lastName: string;
  profileId: number;
  clientShortname?: string | null;
}

export interface UpdateAdminUserPayload {
  firstName?: string;
  lastName?: string;
  profileId?: number;
  clientShortname?: string | null;
  isActive?: boolean;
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

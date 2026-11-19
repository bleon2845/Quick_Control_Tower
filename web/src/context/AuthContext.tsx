"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { apiGetMe, apiLogout, AuthUser } from "@/lib/api";
import { canAccessFeature, canAccessHref } from "@/lib/feature-access";

interface AuthContextValue {
  user: AuthUser | null;
  isLoading: boolean;
  /** True when the session cookie was validated via /api/auth/me. */
  isAuthenticated: boolean;
  login: (user: AuthUser) => void;
  logout: () => void;
  hasPermission: (permission: string) => boolean;
  hasFeature: (pageKey: string, featureKey: string, options?: { write?: boolean }) => boolean;
  canAccessPath: (
    href: string,
    options?: { write?: boolean; exact?: boolean },
  ) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/** Legacy key from QCT-2026-02 (JWT must not live in JS-accessible storage). */
const LEGACY_TOKEN_KEY = "qct-token";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    try {
      localStorage.removeItem(LEGACY_TOKEN_KEY);
    } catch {
      // ignore storage access errors (private mode, etc.)
    }

    apiGetMe()
      .then(({ user: me }) => {
        setUser(me);
      })
      .catch(() => {
        setUser(null);
      })
      .finally(() => setIsLoading(false));
  }, []);

  const login = useCallback((newUser: AuthUser) => {
    try {
      localStorage.removeItem(LEGACY_TOKEN_KEY);
    } catch {
      // ignore
    }
    setUser(newUser);
  }, []);

  const logout = useCallback(() => {
    apiLogout().finally(() => {
      try {
        localStorage.removeItem(LEGACY_TOKEN_KEY);
      } catch {
        // ignore
      }
      setUser(null);
      router.push("/");
    });
  }, [router]);

  const hasPermission = useCallback(
    (permission: string) => user?.profile.permissions.includes(permission) ?? false,
    [user],
  );

  const hasFeature = useCallback(
    (pageKey: string, featureKey: string, options?: { write?: boolean }) =>
      canAccessFeature(user, pageKey, featureKey, options),
    [user],
  );

  const canAccessPath = useCallback(
    (href: string, options?: { write?: boolean; exact?: boolean }) =>
      canAccessHref(user, href, options),
    [user],
  );

  const value = useMemo(
    () => ({
      user,
      isLoading,
      isAuthenticated: Boolean(user),
      login,
      logout,
      hasPermission,
      hasFeature,
      canAccessPath,
    }),
    [user, isLoading, login, logout, hasPermission, hasFeature, canAccessPath],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}

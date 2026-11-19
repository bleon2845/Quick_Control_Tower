"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { canAccessHref } from "@/lib/feature-access";

const ALWAYS_ALLOWED = new Set(["/platform"]);

function fallbackHref(user: NonNullable<ReturnType<typeof useAuth>["user"]>): string {
  if (user.userType === "client") {
    return "/platform/customer-kpi/inbound";
  }
  const first = user.features?.items?.find((i) => i.canRead || i.canWrite)?.href;
  return first || "/platform";
}

export default function PlatformFeatureGuard({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (isLoading || !user) return;
    const path = pathname.replace(/\/$/, "") || "/platform";
    if (ALWAYS_ALLOWED.has(path)) return;
    if (user.features?.fullAccess || user.profile?.name === "company_admin") return;
    if (canAccessHref(user, path)) return;
    router.replace(fallbackHref(user));
  }, [isLoading, user, pathname, router]);

  return <>{children}</>;
}

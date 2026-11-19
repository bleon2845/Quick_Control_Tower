"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/platform/AppShell";
import PlatformFeatureGuard from "@/components/platform/PlatformFeatureGuard";
import { useAuth } from "@/context/AuthContext";

export default function PlatformLayout({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace("/");
    }
  }, [isLoading, user, router]);

  if (isLoading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-quick-black">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
      </div>
    );
  }

  return (
    <AppShell>
      <PlatformFeatureGuard>{children}</PlatformFeatureGuard>
    </AppShell>
  );
}

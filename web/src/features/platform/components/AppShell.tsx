"use client";

import ApiOfflineBanner from "@/features/platform/components/ApiOfflineBanner";
import { PlatformChrome } from "@/features/platform/components/PlatformChrome";

export default function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen flex-col overflow-hidden bg-cabina-bg font-plex text-cabina-t1">
      <PlatformChrome />
      <main
        data-theme="cabina"
        className="relative min-h-0 flex-1 overflow-auto bg-cabina-bg p-3 font-plex text-cabina-t1 sm:p-5 lg:p-6"
      >
        <div className="mb-4">
          <ApiOfflineBanner />
        </div>
        {children}
      </main>
    </div>
  );
}

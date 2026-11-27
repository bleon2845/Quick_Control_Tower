"use client";

import ApiOfflineBanner from "@/components/platform/ApiOfflineBanner";
import { PlatformChrome } from "@/features/platform/components/PlatformChrome";
import { UiThemeProvider } from "@/context/UiThemeContext";

export default function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div data-theme="cabina" className="flex h-screen flex-col overflow-hidden bg-cabina-bg font-plex text-cabina-t1">
      <PlatformChrome />
      <UiThemeProvider theme="ledger">
        <main data-theme="ledger" className="relative min-h-0 flex-1 overflow-auto bg-ledger-paper p-3 text-ledger-ink sm:p-5 lg:p-6">
          <div className="mb-4">
            <ApiOfflineBanner />
          </div>
          {children}
        </main>
      </UiThemeProvider>
    </div>
  );
}

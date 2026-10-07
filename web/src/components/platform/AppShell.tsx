"use client";

import { useEffect, useState } from "react";
import { LogOut, Menu, PanelLeft, PanelLeftClose, X } from "lucide-react";
import LanguageSwitcher from "@/components/LanguageSwitcher";
import ApiOfflineBanner from "@/components/platform/ApiOfflineBanner";
import AppSidebar from "@/components/platform/AppSidebar";
import { UiThemeProvider } from "@/context/UiThemeContext";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";

const SIDEBAR_HIDDEN_KEY = "qct-sidebar-hidden";

export default function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { t } = useTranslation();
  const [collapsed, setCollapsed] = useState(false);
  const [sidebarHidden, setSidebarHidden] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const stored = localStorage.getItem(SIDEBAR_HIDDEN_KEY);
    if (stored === "true") setSidebarHidden(true);
  }, []);

  const toggleSidebarHidden = () => {
    setSidebarHidden((prev) => {
      const next = !prev;
      localStorage.setItem(SIDEBAR_HIDDEN_KEY, String(next));
      if (!next) setCollapsed(false);
      return next;
    });
  };

  const showDesktopSidebar = !sidebarHidden;

  return (
    <div className="flex h-screen overflow-hidden bg-quick-black">
      {showDesktopSidebar && (
        <div className="hidden h-screen shrink-0 lg:flex">
          <AppSidebar collapsed={collapsed} onToggleCollapse={() => setCollapsed((v) => !v)} />
        </div>
      )}

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-black/70"
            onClick={() => setMobileOpen(false)}
            aria-hidden
          />
          <div className="relative h-full w-64 bg-quick-gray-dark shadow-xl">
            <AppSidebar collapsed={false} onToggleCollapse={() => setMobileOpen(false)} />
          </div>
        </div>
      )}

      <UiThemeProvider theme="ledger">
      <div
        data-theme="ledger"
        className="flex h-screen min-w-0 flex-1 flex-col overflow-hidden bg-ledger-paper text-ledger-ink"
      >
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-ledger-rule bg-ledger-paper px-3 sm:h-16 sm:px-6">
          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              className="rounded-[6px] p-2 text-ledger-ink-2 transition hover:bg-ledger-neutral-bg hover:text-ledger-ink lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label={t("nav.menu")}
            >
              <Menu className="h-5 w-5" strokeWidth={1.75} />
            </button>

            <button
              type="button"
              className="hidden rounded-[6px] p-2 text-ledger-ink-2 transition hover:bg-ledger-neutral-bg hover:text-ledger-ink lg:inline-flex"
              onClick={toggleSidebarHidden}
              aria-label={sidebarHidden ? t("sidebar.show") : t("sidebar.hide")}
              title={sidebarHidden ? t("sidebar.show") : t("sidebar.hide")}
            >
              {sidebarHidden ? (
                <PanelLeft className="h-5 w-5" strokeWidth={1.75} />
              ) : (
                <PanelLeftClose className="h-5 w-5" strokeWidth={1.75} />
              )}
            </button>

            {mobileOpen && (
              <button
                type="button"
                className="rounded-[6px] p-2 text-ledger-ink lg:hidden"
                onClick={() => setMobileOpen(false)}
              >
                <X className="h-5 w-5" strokeWidth={1.75} />
              </button>
            )}

            <div className="hidden sm:block">
              <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-ledger-ink-3">
                Quick Control Tower
              </p>
              <p className="truncate text-[13px] text-ledger-ink">{user?.email}</p>
            </div>
          </div>

          <div className="flex items-center gap-3 sm:gap-4">
            <LanguageSwitcher />
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-2 rounded-[6px] bg-[#1C1B19] px-3 py-1.5 text-sm font-medium text-[#F4F1E8] transition hover:bg-[#34332e]"
            >
              <LogOut className="h-4 w-4" strokeWidth={1.75} />
              <span className="hidden sm:inline">{t("nav.logout")}</span>
            </button>
          </div>
        </header>

        <main className="relative flex-1 overflow-auto bg-ledger-paper p-3 sm:p-5 lg:p-6">
          <div className="mb-4">
            <ApiOfflineBanner />
          </div>
          {sidebarHidden && (
            <button
              type="button"
              onClick={toggleSidebarHidden}
              className="mb-4 hidden items-center gap-2 rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-2 text-sm text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink lg:inline-flex"
              aria-label={t("sidebar.show")}
            >
              <PanelLeft className="h-4 w-4 text-ledger-ink-2" strokeWidth={1.75} />
              {t("sidebar.show")}
            </button>
          )}
          {children}
        </main>
      </div>
      </UiThemeProvider>
    </div>
  );
}

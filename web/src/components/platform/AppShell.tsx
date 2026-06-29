"use client";

import { useEffect, useState } from "react";
import { LogOut, Menu, PanelLeft, PanelLeftClose, X } from "lucide-react";
import LanguageSwitcher from "@/components/LanguageSwitcher";
import ApiOfflineBanner from "@/components/platform/ApiOfflineBanner";
import AppSidebar from "@/components/platform/AppSidebar";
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

      <div className="flex h-screen min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-white/5 bg-quick-gray-dark/90 px-3 backdrop-blur-md sm:h-16 sm:px-6">
          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              className="rounded-lg p-2 text-quick-gray-light transition hover:bg-white/5 hover:text-white lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label={t("nav.menu")}
            >
              <Menu className="h-5 w-5" />
            </button>

            <button
              type="button"
              className="hidden rounded-lg p-2 text-quick-gray-light transition hover:bg-white/5 hover:text-white lg:inline-flex"
              onClick={toggleSidebarHidden}
              aria-label={sidebarHidden ? t("sidebar.show") : t("sidebar.hide")}
              title={sidebarHidden ? t("sidebar.show") : t("sidebar.hide")}
            >
              {sidebarHidden ? <PanelLeft className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
            </button>

            {mobileOpen && (
              <button
                type="button"
                className="rounded-lg p-2 text-white lg:hidden"
                onClick={() => setMobileOpen(false)}
              >
                <X className="h-5 w-5" />
              </button>
            )}

            <div className="hidden sm:block">
              <p className="text-[10px] uppercase tracking-widest text-quick-gray-light sm:text-xs">
                Quick Control Tower
              </p>
              <p className="truncate text-sm font-medium text-white">{user?.email}</p>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <LanguageSwitcher />
            <button type="button" onClick={logout} className="btn-primary text-sm">
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">{t("nav.logout")}</span>
            </button>
          </div>
        </header>

        <main className="relative flex-1 overflow-auto p-3 sm:p-5 lg:p-6">
          <div className="mb-4">
            <ApiOfflineBanner />
          </div>
          {sidebarHidden && (
            <button
              type="button"
              onClick={toggleSidebarHidden}
              className="mb-4 hidden items-center gap-2 rounded-lg border border-white/10 bg-quick-gray-dark/90 px-3 py-2 text-sm text-quick-gray-light transition hover:border-quick-yellow/30 hover:text-white lg:inline-flex"
              aria-label={t("sidebar.show")}
            >
              <PanelLeft className="h-4 w-4 text-quick-yellow" />
              {t("sidebar.show")}
            </button>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}

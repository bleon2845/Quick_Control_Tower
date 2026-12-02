"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, LogOut, Menu, Settings } from "lucide-react";
import LanguageSwitcher from "@/shared/ui/language-switcher";
import { useAuth } from "@/context/AuthContext";
import { activeModuleId, visibleModules, type NavModule } from "@/features/platform/model/navigation";
import { MODULE_ICONS } from "@/features/platform/components/module-icons";
import { MobileNav } from "@/features/platform/components/MobileNav";
import { ModuleMenu } from "@/features/platform/components/ModuleMenu";
import { ModuleSubnav } from "@/features/platform/components/ModuleSubnav";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";

function initials(email?: string) {
  const local = email?.split("@")[0] ?? "";
  const parts = local.split(/[._\-]+/).filter(Boolean);
  const letters = parts.length >= 2 ? `${parts[0][0] ?? ""}${parts[1][0] ?? ""}` : local.slice(0, 2);
  return letters.toUpperCase() || "Q";
}

export function PlatformChrome() {
  const pathname = usePathname();
  const router = useRouter();
  const { t } = useTranslation();
  const { user, logout, canAccessPath } = useAuth();
  const fullAccess = Boolean(user?.features?.fullAccess || user?.profile?.name === "company_admin");
  const modules = useMemo(
    () => visibleModules({ isClient: user?.userType === "client", fullAccess, canAccessPath }),
    [canAccessPath, fullAccess, user?.userType],
  );
  const currentId = activeModuleId(pathname);
  const current = modules.find((module) => module.id === currentId) ?? null;
  const [openId, setOpenId] = useState<string | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [menuPos, setMenuPos] = useState({ left: 16, caret: 24 });
  const barRef = useRef<HTMLElement>(null);
  const armed = useRef<string | null>(null);

  const closeMenus = useCallback(() => {
    setOpenId(null);
    setMobileOpen(false);
    setAccountOpen(false);
  }, []);

  useEffect(() => {
    closeMenus();
  }, [pathname, closeMenus]);

  const positionMenu = useCallback((button: HTMLElement) => {
    const buttonBox = button.getBoundingClientRect();
    const viewportWidth = document.documentElement.clientWidth;
    const panelWidth = Math.min(1040, viewportWidth - 32);
    const buttonCenter = buttonBox.left + buttonBox.width / 2;
    // Anchor the mega-menu under the trigger, clamped to the viewport.
    const idealLeft = buttonCenter - panelWidth / 2;
    const left = Math.min(viewportWidth - panelWidth - 16, Math.max(16, idealLeft));
    const caret = Math.min(panelWidth - 24, Math.max(16, buttonCenter - left - 6));
    setMenuPos({ left, caret });
  }, []);

  const openModule = useCallback(
    (module: NavModule, button?: HTMLElement | null) => {
      if (module.links.length === 0) return;
      setAccountOpen(false);
      setMobileOpen(false);
      setOpenId(module.id);
      if (button) positionMenu(button);
    },
    [positionMenu],
  );

  useEffect(() => {
    if (!openId) return;
    function onResize() {
      const button = document.getElementById(`module-${openId}`);
      if (button) positionMenu(button);
    }
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [openId, positionMenu]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const typing = target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT" || target.isContentEditable);
      if (typing || event.metaKey || event.ctrlKey || event.altKey) return;
      const key = event.key.toLowerCase();
      if (event.key === "Escape") {
        setAccountOpen(false);
        setMobileOpen(false);
        return;
      }
      if (armed.current === "g") {
        armed.current = null;
        const destination = modules.find((item) => item.shortcut === key);
        if (!destination) return;
        event.preventDefault();
        if (destination.links.length === 0) {
          router.push(destination.href);
          return;
        }
        const button = document.getElementById(`module-${destination.id}`);
        openModule(destination, button);
        return;
      }
      if (key === "g") armed.current = "g";
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [modules, openModule, router]);

  const openModuleData = modules.find((module) => module.id === openId) ?? null;
  const textModules = modules.filter((module) => !module.gear);
  const settings = modules.find((module) => module.gear);

  return (
    <>
      <header ref={barRef} className="fixed left-5 right-5 top-[14px] z-50 flex h-[52px] items-center gap-2 rounded-2xl bg-bar-bg pl-[18px] pr-2 shadow-bar">
        <Link href={modules[0]?.href ?? "/platform"} className={`shrink-0 ${cabinaFocus}`} aria-label={t("sidebar.home")}>
          <Image src="/images/landing/logo-claro.png" alt="" width={120} height={22} className="h-[22px] w-auto" priority />
        </Link>
        <span className="mx-1 hidden h-5 w-px bg-bar-sep min-[861px]:block" aria-hidden />
        <nav className="hidden min-w-0 flex-1 items-center gap-1 overflow-x-auto min-[861px]:flex" aria-label={t("platformChrome.modules")}>
          {textModules.map((module) => (
            <ModuleButton
              key={module.id}
              module={module}
              active={module.id === currentId}
              open={module.id === openId}
              label={t(module.labelKey)}
              onOpen={openModule}
              onClose={() => setOpenId(null)}
            />
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-1">
          <div className="hidden min-[861px]:block">
            <LanguageSwitcher />
          </div>
          {settings ? (
            <button
              id="module-settings"
              type="button"
              aria-label={t(settings.labelKey)}
              aria-expanded={openId === "settings"}
              aria-controls="settings-menu"
              onClick={(event) => (openId === "settings" ? setOpenId(null) : openModule(settings, event.currentTarget))}
              className={`hidden h-9 w-9 items-center justify-center rounded-lg min-[861px]:inline-flex ${cabinaFocus} ${
                currentId === "settings" ? "bg-bar-act text-bar-act-tx" : openId === "settings" ? "bg-bar-open text-cabina-s1" : "text-bar-tx hover:bg-bar-open hover:text-cabina-s1"
              }`}
            >
              <Settings className="h-4 w-4" aria-hidden />
            </button>
          ) : null}
          <button
            type="button"
            aria-label={t("platformChrome.account")}
            aria-expanded={accountOpen}
            onClick={() => {
              setOpenId(null);
              setAccountOpen((value) => !value);
            }}
            className={`flex h-[30px] w-[30px] items-center justify-center rounded-full bg-cabina-y text-[10px] font-semibold text-cabina-on-y ${cabinaFocus}`}
          >
            {initials(user?.email)}
          </button>
          <button
            type="button"
            className={`inline-flex h-10 w-10 items-center justify-center rounded-lg text-bar-tx min-[861px]:hidden ${cabinaFocus}`}
            aria-label={t("platformChrome.modules")}
            aria-expanded={mobileOpen}
            onClick={() => {
              setOpenId(null);
              setAccountOpen(false);
              setMobileOpen(true);
            }}
          >
            <Menu className="h-5 w-5" aria-hidden />
          </button>
        </div>
        {accountOpen ? (
          <div className="absolute right-2 top-[58px] z-50 w-64 rounded-xl border border-menu-border bg-menu-bg p-3 text-cabina-t1 shadow-menu">
            <p className="truncate text-[13px] font-medium">{user?.email}</p>
            <div className="mt-3 min-[861px]:hidden">
              <LanguageSwitcher />
            </div>
            <button type="button" onClick={logout} className={`mt-3 inline-flex h-8 items-center gap-2 rounded-lg bg-cabina-t1 px-3 text-[13px] font-semibold text-th-tx ${cabinaFocus}`}>
              <LogOut className="h-4 w-4" aria-hidden />
              {t("nav.logout")}
            </button>
          </div>
        ) : null}
      </header>
      {accountOpen ? (
        <button type="button" className="fixed inset-0 z-40" aria-label={t("platformChrome.closeMenu")} onClick={() => setAccountOpen(false)} />
      ) : null}
      {openModuleData ? (
        <ModuleMenu
          module={openModuleData}
          label={t(openModuleData.labelKey)}
          left={menuPos.left}
          caret={menuPos.caret}
          onClose={() => setOpenId(null)}
          t={t}
        />
      ) : null}
      {mobileOpen ? (
        <MobileNav modules={modules} pathname={pathname} label={t("platformChrome.modules")} closeLabel={t("platformChrome.closeMenu")} onClose={() => setMobileOpen(false)} t={t} />
      ) : null}
      <div className="pointer-events-none h-[78px] shrink-0" aria-hidden />
      <ModuleSubnav module={current} pathname={pathname} label={current ? t(current.labelKey) : ""} t={t} />
    </>
  );
}

function ModuleButton({
  module,
  active,
  open,
  label,
  onOpen,
  onClose,
}: {
  module: NavModule;
  active: boolean;
  open: boolean;
  label: string;
  onOpen: (module: NavModule, button: HTMLElement) => void;
  onClose: () => void;
}) {
  const Icon = MODULE_ICONS[module.id];
  const className = `inline-flex h-9 shrink-0 items-center gap-1.5 rounded-lg px-3 text-[13px] ${cabinaFocus} ${
    active ? "bg-bar-act font-semibold text-bar-act-tx" : open ? "bg-bar-open text-cabina-s1" : "font-medium text-bar-tx hover:bg-bar-open hover:text-cabina-s1"
  }`;
  if (module.links.length === 0) {
    return (
      <Link href={module.href} className={className} aria-current={active ? "page" : undefined}>
        {Icon ? <Icon className="h-[15px] w-[15px]" aria-hidden /> : null}
        {label}
      </Link>
    );
  }
  return (
    <button
      id={`module-${module.id}`}
      type="button"
      className={className}
      aria-expanded={open}
      aria-controls={`${module.id}-menu`}
      onClick={(event) => (open ? onClose() : onOpen(module, event.currentTarget))}
    >
      {Icon ? <Icon className="h-[15px] w-[15px]" aria-hidden /> : null}
      {label}
      <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
    </button>
  );
}

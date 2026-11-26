"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ChevronDown, Menu, X } from "lucide-react";
import LoginModal from "@/components/LoginModal";
import { OPEN_LOGIN_EVENT } from "@/components/Header";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { ModulesMenu } from "@/features/landing/components/ModulesMenu";
import { PublicLanguageSwitcher } from "@/features/landing/components/PublicLanguageSwitcher";
import { useQuoteSession } from "@/features/quotes/quote-session";

const NAV = [
  { href: "#plataforma", labelKey: "landing.chrome.nav.platform" },
  { href: "#red", labelKey: "landing.chrome.nav.transportation" },
  { href: "#agentes", labelKey: "landing.chrome.nav.agents" },
  { href: "#equipo", labelKey: "landing.chrome.nav.team" },
] as const;

export function PublicTopBar() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { openQuote } = useQuoteSession();
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [caretLeft, setCaretLeft] = useState(80);

  useEffect(() => {
    const openLogin = () => setLoginOpen(true);
    window.addEventListener(OPEN_LOGIN_EVENT, openLogin);
    return () => window.removeEventListener(OPEN_LOGIN_EVENT, openLogin);
  }, []);

  useEffect(() => {
    let armed = false;
    let timer = 0;
    const onKey = (event: KeyboardEvent) => {
      const target = event.target;
      if (target instanceof HTMLElement && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) {
        return;
      }
      if (event.key === "Escape") {
        setMenuOpen(false);
        setMobileOpen(false);
        return;
      }
      const key = event.key.toLowerCase();
      if (key === "g" && !event.metaKey && !event.ctrlKey && !event.altKey) {
        armed = true;
        window.clearTimeout(timer);
        timer = window.setTimeout(() => {
          armed = false;
        }, 1000);
        return;
      }
      if (armed && key === "m") {
        event.preventDefault();
        armed = false;
        setMenuOpen(true);
        setMobileOpen(false);
        return;
      }
      armed = false;
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const button = document.getElementById("public-modules-button");
    if (!button) return;
    const rect = button.getBoundingClientRect();
    const menuWidth = Math.min(1040, window.innerWidth - 32);
    const menuLeft = (window.innerWidth - menuWidth) / 2;
    setCaretLeft(Math.max(24, rect.left + rect.width / 2 - menuLeft - 7));
  }, [menuOpen]);

  const closeMenus = () => {
    setMenuOpen(false);
    setMobileOpen(false);
  };

  const linkClass = "flex h-[38px] items-center whitespace-nowrap rounded-[10px] px-[13px] text-[14.5px] font-medium text-grafito-d2 hover:bg-grafito-ink2 hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y max-[860px]:h-[46px]";

  return (
    <>
      <header className="fixed left-1/2 top-4 z-50 flex h-[60px] w-[min(1376px,calc(100%-32px))] -translate-x-1/2 items-center gap-2 rounded-2xl bg-bar-bg/90 px-5 pr-2.5 font-plex shadow-bar backdrop-blur-[10px] max-[560px]:pl-3.5">
        <a href="#inicio" aria-label="Quick.us" className="shrink-0 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
          <img src="/images/landing/logo-claro.png" alt="" className="h-[26px] w-auto" />
        </a>
        <span className="mx-2.5 h-6 w-px bg-bar-sep max-[860px]:hidden" aria-hidden />
        <nav
          className={`${mobileOpen ? "fixed left-4 right-4 top-[84px] z-50 flex flex-col rounded-2xl border border-grafito-line bg-grafito-ink p-2.5 shadow-menu" : "hidden"} min-[861px]:flex min-[861px]:flex-1 min-[861px]:flex-row min-[861px]:gap-0.5`}
          aria-label={t("landing.chrome.primaryNav")}
        >
          <a href="#plataforma" onClick={closeMenus} className={linkClass}>
            {t("landing.chrome.nav.platform")}
          </a>
          <button
            id="public-modules-button"
            type="button"
            aria-expanded={menuOpen}
            aria-controls="public-modules-menu"
            onClick={() => {
              setMenuOpen((open) => !open);
              setMobileOpen(false);
            }}
            className={`flex h-[38px] items-center gap-1.5 whitespace-nowrap rounded-[10px] px-[13px] text-[14.5px] font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y max-[860px]:h-[46px] ${
              menuOpen ? "bg-grafito-ink3 text-grafito-d1" : "text-grafito-d2 hover:bg-grafito-ink2 hover:text-grafito-d1"
            }`}
          >
            {t("landing.chrome.nav.modules")}
            <ChevronDown className={`h-3.5 w-3.5 motion-reduce:transition-none ${menuOpen ? "rotate-180" : ""}`} aria-hidden />
          </button>
          {NAV.slice(1).map((item) => (
            <a key={item.href} href={item.href} onClick={closeMenus} className={linkClass}>
              {t(item.labelKey)}
            </a>
          ))}
          <button type="button" onClick={() => { closeMenus(); openQuote(); }} className={linkClass}>
            {t("landing.chrome.nav.quote")}
          </button>
        </nav>
        <div className="ml-auto flex items-center gap-2 min-[861px]:ml-0">
          <PublicLanguageSwitcher />
          {user ? (
            <Link href="/platform" className="inline-flex h-9 items-center rounded-[9px] bg-cabina-y px-3.5 text-sm font-semibold text-cabina-on-y hover:bg-cabina-y-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y max-[560px]:px-2.5">
              {t("nav.dashboard")}
            </Link>
          ) : (
            <button
              type="button"
              onClick={() => setLoginOpen(true)}
              className="inline-flex h-9 items-center rounded-[9px] bg-cabina-y px-3.5 text-sm font-semibold text-cabina-on-y hover:bg-cabina-y-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y max-[560px]:px-2.5"
            >
              {t("landing.chrome.signIn")}
            </button>
          )}
          <button
            type="button"
            className="grid h-10 w-10 place-items-center rounded-[10px] text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y min-[861px]:hidden"
            aria-expanded={mobileOpen}
            aria-label={t("nav.menu")}
            onClick={() => {
              setMobileOpen((open) => !open);
              setMenuOpen(false);
            }}
          >
            {mobileOpen ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
          </button>
        </div>
      </header>
      <button
        type="button"
        aria-label={t("landing.chrome.closeMenu")}
        tabIndex={menuOpen ? 0 : -1}
        className={`fixed inset-0 z-[48] bg-[var(--menu-scrim)] motion-reduce:transition-none ${menuOpen ? "visible opacity-100" : "pointer-events-none invisible opacity-0"}`}
        onClick={closeMenus}
      />
      <ModulesMenu open={menuOpen} caretLeft={caretLeft} onNavigate={closeMenus} />
      <LoginModal isOpen={loginOpen} onClose={() => setLoginOpen(false)} />
    </>
  );
}

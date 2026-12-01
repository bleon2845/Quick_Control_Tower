"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ChevronDown, Menu, X } from "lucide-react";
import { LoginModal } from "@/features/auth";
import { OPEN_LOGIN_EVENT } from "@/features/landing/model/open-login";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { ModulesMenu } from "@/features/landing/components/ModulesMenu";
import { PublicLanguageSwitcher } from "@/features/landing/components/PublicLanguageSwitcher";
import { activeLanguage, trackQuoteOpen } from "@/features/landing/analytics/events";
import { useQuoteSession } from "@/features/quotes";

const LINKS = [
  { href: "#red", labelKey: "landing.chrome.nav.services" },
  { href: "#agentes", labelKey: "landing.chrome.nav.agents" },
  { href: "#equipo", labelKey: "landing.chrome.nav.team" },
  { href: "#preguntas", labelKey: "landing.chrome.nav.faq" },
] as const;

export function PublicTopBar() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { openQuote, quoteOpen } = useQuoteSession();
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [caretLeft, setCaretLeft] = useState(80);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const mobileFromKeyboard = useRef(false);
  const platformButtonRef = useRef<HTMLButtonElement | null>(null);
  const mobileNavRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const openLogin = () => setLoginOpen(true);
    window.addEventListener(OPEN_LOGIN_EVENT, openLogin);
    return () => window.removeEventListener(OPEN_LOGIN_EVENT, openLogin);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      if (mobileOpen) {
        setMobileOpen(false);
        menuButtonRef.current?.focus();
      }
      if (menuOpen) {
        setMenuOpen(false);
        if (window.matchMedia("(max-width: 1023px)").matches) menuButtonRef.current?.focus();
        else platformButtonRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen, mobileOpen]);

  useEffect(() => {
    if (!mobileOpen || !mobileFromKeyboard.current) return;
    mobileNavRef.current?.querySelector<HTMLElement>("a, button")?.focus();
  }, [mobileOpen]);

  useEffect(() => {
    if (!menuOpen) return;
    const onFocus = (event: FocusEvent) => {
      const target = event.target;
      if (!(target instanceof Node)) return;
      const menu = document.getElementById("public-modules-menu");
      if (menu?.contains(target) || platformButtonRef.current === target || menuButtonRef.current === target) return;
      setMenuOpen(false);
    };
    document.addEventListener("focusin", onFocus);
    return () => document.removeEventListener("focusin", onFocus);
  }, [menuOpen]);

  useEffect(() => {
    const media = window.matchMedia("(min-width: 1024px)");
    const onChange = () => {
      const active = document.activeElement;
      const menu = document.getElementById("public-modules-menu");
      const inside = active instanceof HTMLElement && ((menu?.contains(active) ?? false) || (mobileNavRef.current?.contains(active) ?? false));
      setMenuOpen(false);
      setMobileOpen(false);
      if (!inside) return;
      window.setTimeout(() => {
        if (media.matches) document.querySelector<HTMLElement>('header button[aria-controls="public-modules-menu"]')?.focus();
        else menuButtonRef.current?.focus();
      }, 0);
    };
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    if (!menuOpen || !platformButtonRef.current) return;
    const rect = platformButtonRef.current.getBoundingClientRect();
    const menuWidth = Math.min(1040, window.innerWidth - 32);
    const menuLeft = (window.innerWidth - menuWidth) / 2;
    setCaretLeft(Math.max(24, rect.left + rect.width / 2 - menuLeft - 7));
  }, [menuOpen]);

  const closeMobile = () => {
    setMobileOpen(false);
    menuButtonRef.current?.focus();
  };

  const focusSection = (href: string) => {
    const id = href.startsWith("#") ? href.slice(1) : "";
    const target = id ? document.getElementById(id) : null;
    if (!target) return;
    target.tabIndex = -1;
    window.setTimeout(() => target.focus({ preventScroll: true }), 0);
  };

  const openPlatform = (button: HTMLButtonElement, keyboard: boolean) => {
    platformButtonRef.current = button;
    setMobileOpen(false);
    setMenuOpen((open) => {
      const next = !open;
      if (next && keyboard) {
        window.setTimeout(() => {
          document.querySelector<HTMLElement>("#public-modules-menu a")?.focus();
        }, 0);
      }
      return next;
    });
  };

  const requestQuote = () => {
    setMobileOpen(false);
    setMenuOpen(false);
    if (!quoteOpen) trackQuoteOpen("header", activeLanguage());
    openQuote();
  };

  const linkClass = "flex h-11 items-center whitespace-nowrap rounded-[10px] px-2 text-[13.5px] font-medium text-grafito-d2 hover:bg-grafito-ink2 hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y min-[1280px]:px-[13px] min-[1280px]:text-[14.5px]";
  const accountClass = "inline-flex h-11 items-center whitespace-nowrap rounded-[9px] border border-grafito-line2 px-3 text-sm font-semibold text-grafito-d1 hover:bg-grafito-ink3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y";

  const account = user ? (
    <Link href="/platform" className={accountClass} onClick={() => setMobileOpen(false)}>
      {t("nav.dashboard")}
    </Link>
  ) : (
    <button type="button" onClick={() => { setMobileOpen(false); setLoginOpen(true); }} className={accountClass}>
      {t("landing.chrome.signIn")}
    </button>
  );

  return (
    <>
      <header className="fixed left-1/2 top-4 z-50 flex h-[60px] w-[min(1376px,calc(100%-32px))] -translate-x-1/2 items-center gap-2 rounded-2xl bg-bar-bg/90 px-3 pr-2 font-plex shadow-bar backdrop-blur-[10px] min-[1280px]:px-5">
        <a href="#inicio" aria-label="Quick.us" className="inline-flex h-11 shrink-0 items-center rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
          <Image src="/images/landing/logo-claro.png" alt="" width={1090} height={275} sizes="140px" priority className="h-[26px] w-auto" />
        </a>
        <nav className="hidden min-w-0 flex-1 items-center gap-0.5 min-[1024px]:flex" aria-label={t("landing.chrome.primaryNav")}>
          <a href="#red" className={linkClass}>{t("landing.chrome.nav.services")}</a>
          <button
            type="button"
            aria-expanded={menuOpen}
            aria-controls="public-modules-menu"
            onClick={(event) => openPlatform(event.currentTarget, event.detail === 0)}
            className={`flex h-11 items-center gap-1 whitespace-nowrap rounded-[10px] px-2 text-[13.5px] font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y min-[1280px]:px-[13px] min-[1280px]:text-[14.5px] ${
              menuOpen ? "bg-grafito-ink3 text-grafito-d1" : "text-grafito-d2 hover:bg-grafito-ink2 hover:text-grafito-d1"
            }`}
          >
            {t("landing.chrome.nav.platform")}
            <ChevronDown className={`h-3.5 w-3.5 motion-reduce:transition-none ${menuOpen ? "rotate-180" : ""}`} aria-hidden />
          </button>
          {LINKS.slice(1).map((item) => (
            <a key={item.href} href={item.href} className={linkClass}>{t(item.labelKey)}</a>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <div className="hidden min-[1024px]:block">
            <PublicLanguageSwitcher />
          </div>
          <div className="hidden min-[1024px]:block">{account}</div>
          <button
            type="button"
            onClick={requestQuote}
            className="inline-flex h-11 items-center whitespace-nowrap rounded-[9px] bg-cabina-y px-3 text-sm font-semibold text-cabina-on-y hover:bg-cabina-y-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
          >
            {t("landing.chrome.nav.quote")}
          </button>
          <button
            ref={menuButtonRef}
            type="button"
            className="grid h-11 w-11 place-items-center rounded-[10px] text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y min-[1024px]:hidden"
            aria-expanded={mobileOpen}
            aria-controls="public-mobile-nav"
            aria-label={t("nav.menu")}
            onClick={(event) => {
              mobileFromKeyboard.current = event.detail === 0;
              setMenuOpen(false);
              setMobileOpen((open) => !open);
            }}
          >
            {mobileOpen ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
          </button>
        </div>
      </header>
      <nav
        ref={mobileNavRef}
        id="public-mobile-nav"
        aria-label={t("landing.chrome.primaryNav")}
        className={`${mobileOpen ? "flex" : "hidden"} fixed left-4 right-4 top-[84px] z-50 flex-col gap-1 rounded-2xl border border-grafito-line bg-grafito-ink p-2.5 shadow-menu min-[1024px]:hidden`}
      >
        {LINKS.map((item) => (
          <a key={item.href} href={item.href} onClick={closeMobile} className="flex h-11 items-center rounded-[10px] px-3 text-[15px] font-medium text-grafito-d1 hover:bg-grafito-ink2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
            {t(item.labelKey)}
          </a>
        ))}
        <button
          type="button"
          aria-expanded={menuOpen}
          aria-controls="public-modules-menu"
          onClick={(event) => openPlatform(event.currentTarget, event.detail === 0)}
          className="flex h-11 items-center justify-between rounded-[10px] px-3 text-left text-[15px] font-medium text-grafito-d1 hover:bg-grafito-ink2"
        >
          {t("landing.chrome.nav.platform")}
          <ChevronDown className="h-4 w-4" aria-hidden />
        </button>
        <div className="flex items-center justify-between gap-3 px-1 py-1">
          <PublicLanguageSwitcher touch />
          {account}
        </div>
      </nav>
      <div
        aria-hidden
        className={`fixed inset-0 z-[48] bg-[var(--menu-scrim)] motion-reduce:transition-none ${menuOpen ? "visible opacity-100" : "pointer-events-none invisible opacity-0"}`}
        onClick={() => setMenuOpen(false)}
      />
      <ModulesMenu
        open={menuOpen}
        caretLeft={caretLeft}
        onNavigate={(href) => {
          setMenuOpen(false);
          setMobileOpen(false);
          focusSection(href);
        }}
      />
      <LoginModal isOpen={loginOpen} onClose={() => setLoginOpen(false)} />
    </>
  );
}

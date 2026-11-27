"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogIn, LogOut, Menu, X } from "lucide-react";
import BrandLogo from "@/shared/ui/brand-logo";
import { LoginModal } from "@/features/auth";
import LanguageSwitcher from "@/shared/ui/language-switcher";
import { OPEN_LOGIN_EVENT } from "@/features/landing";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";


export default function QuotePageHeader() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  // Landing sections (module cards, CTA band) request the login modal through this event.
  useEffect(() => {
    const openLogin = () => setIsLoginOpen(true);
    window.addEventListener(OPEN_LOGIN_EVENT, openLogin);
    return () => window.removeEventListener(OPEN_LOGIN_EVENT, openLogin);
  }, []);

  const navLinks = [
    { href: "/#inicio", label: t("nav.home") },
    { href: "/#plataforma", label: t("nav.platform") },
    { href: "/#integraciones", label: t("nav.integrations") },
    { href: "/#beneficios", label: t("nav.benefits") },
    { href: "/#contacto", label: t("nav.contact") },
    { href: "/quotes", label: t("nav.quotes") },
  ];

  const linkClass = (href: string) =>
    pathname === href
      ? "text-sm font-medium text-quick-yellow"
      : "text-sm font-medium text-[#C9C5BC] transition-colors hover:text-quick-yellow";

  return (
    <>
      <header className="fixed top-0 z-50 w-full border-b border-white/10 bg-[#141414]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/#inicio" className="flex items-center" aria-label="Quick.us">
            <BrandLogo priority className="h-8 w-auto sm:h-9" />
          </Link>

          <nav className="hidden items-center gap-5 lg:flex xl:gap-8">
            {navLinks.map((link) =>
              link.href.startsWith("/#") ? (
                <a key={link.href} href={link.href} className={linkClass(link.href)}>
                  {link.label}
                </a>
              ) : (
                <Link key={link.href} href={link.href} className={linkClass(link.href)}>
                  {link.label}
                </Link>
              ),
            )}
          </nav>

          <div className="flex items-center gap-3">
            <LanguageSwitcher />

            {user ? (
              <div className="flex items-center gap-2 sm:gap-3">
                <Link href="/platform" className="btn-secondary text-sm">
                  {t("nav.dashboard")}
                </Link>
                <button type="button" onClick={logout} className="btn-primary text-sm">
                  <LogOut className="h-4 w-4" />
                  <span className="hidden xs:inline sm:inline">{t("nav.logout")}</span>
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setIsLoginOpen(true)}
                className="btn-primary inline-flex text-sm"
              >
                <LogIn className="h-4 w-4" />
                {t("nav.login")}
              </button>
            )}

            <button
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              className="inline-flex items-center justify-center rounded-lg p-2 text-white lg:hidden"
              aria-label={t("nav.menu")}
            >
              {isMobileMenuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
            </button>
          </div>
        </div>

        {isMobileMenuOpen && (
          <div className="border-t border-white/10 bg-[#1a1a1a] lg:hidden">
            <nav className="flex flex-col gap-1 px-4 py-4">
              {navLinks.map((link) =>
                link.href.startsWith("/#") ? (
                  <a
                    key={link.href}
                    href={link.href}
                    onClick={() => setIsMobileMenuOpen(false)}
                    className="rounded-lg px-4 py-3 text-sm font-medium text-quick-gray-light transition-colors hover:bg-white/5 hover:text-quick-yellow"
                  >
                    {link.label}
                  </a>
                ) : (
                  <Link
                    key={link.href}
                    href={link.href}
                    onClick={() => setIsMobileMenuOpen(false)}
                    className={`rounded-lg px-4 py-3 text-sm font-medium transition-colors hover:bg-white/5 hover:text-quick-yellow ${
                      pathname === link.href ? "text-quick-yellow" : "text-quick-gray-light"
                    }`}
                  >
                    {link.label}
                  </Link>
                ),
              )}
              {user ? (
                <>
                  <Link
                    href="/platform"
                    onClick={() => setIsMobileMenuOpen(false)}
                    className="btn-secondary mt-2 w-full"
                  >
                    {t("nav.dashboard")}
                  </Link>
                  <button type="button" onClick={logout} className="btn-primary mt-2 w-full">
                    <LogOut className="h-4 w-4" />
                    {t("nav.logout")}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setIsMobileMenuOpen(false);
                    setIsLoginOpen(true);
                  }}
                  className="btn-primary mt-2 w-full"
                >
                  <LogIn className="h-4 w-4" />
                  {t("nav.login")}
                </button>
              )}
            </nav>
          </div>
        )}
      </header>

      <LoginModal isOpen={isLoginOpen} onClose={() => setIsLoginOpen(false)} />
    </>
  );
}

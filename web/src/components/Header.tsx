"use client";

import { useState } from "react";
import Link from "next/link";
import { LayoutDashboard, LogIn, LogOut, Menu, X } from "lucide-react";
import LoginModal from "./LoginModal";
import LanguageSwitcher from "./LanguageSwitcher";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";

export default function Header() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  const navLinks = [
    { href: "#inicio", label: t("nav.home") },
    { href: "#plataforma", label: t("nav.platform") },
    { href: "#integraciones", label: t("nav.integrations") },
    { href: "#beneficios", label: t("nav.benefits") },
    { href: "#contacto", label: t("nav.contact") },
  ];

  return (
    <>
      <header className="fixed top-0 z-50 w-full border-b border-white/5 bg-quick-black/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <a href="#inicio" className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-quick-yellow">
              <LayoutDashboard className="h-5 w-5 text-quick-black" />
            </div>
            <div className="hidden sm:block">
              <span className="font-display text-lg font-bold tracking-tight text-white">
                Quick
              </span>
              <span className="font-display text-lg font-light text-quick-yellow">
                {" "}
                Control Tower
              </span>
            </div>
          </a>

          <nav className="hidden items-center gap-8 md:flex">
            {navLinks.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-sm font-medium text-quick-gray-light transition-colors hover:text-quick-yellow"
              >
                {link.label}
              </a>
            ))}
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
              className="inline-flex items-center justify-center rounded-lg p-2 text-white md:hidden"
              aria-label={t("nav.menu")}
            >
              {isMobileMenuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
            </button>
          </div>
        </div>

        {isMobileMenuOpen && (
          <div className="border-t border-white/5 bg-quick-gray-dark md:hidden">
            <nav className="flex flex-col gap-1 px-4 py-4">
              {navLinks.map((link) => (
                <a
                  key={link.href}
                  href={link.href}
                  onClick={() => setIsMobileMenuOpen(false)}
                  className="rounded-lg px-4 py-3 text-sm font-medium text-quick-gray-light transition-colors hover:bg-white/5 hover:text-quick-yellow"
                >
                  {link.label}
                </a>
              ))}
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

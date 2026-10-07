"use client";

import Link from "next/link";
import { ArrowRight, LayoutDashboard, LogIn } from "lucide-react";
import { OPEN_LOGIN_EVENT } from "@/components/Header";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function CtaBand() {
  const { t } = useTranslation();
  const { user } = useAuth();

  const primaryClass =
    "inline-flex items-center justify-center gap-2 rounded-md bg-[#141414] px-5 py-3 text-sm font-semibold text-white transition hover:bg-black active:scale-[0.98]";

  return (
    <section className="pt-16 sm:pt-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-5 rounded-[14px] bg-quick-yellow px-6 py-7 text-[#141414] sm:px-9 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="font-serif text-2xl font-normal sm:text-[28px]">{t("landing.cta.title")}</h2>
            <p className="mt-1 text-sm text-[#3d3300]">{t("landing.cta.body")}</p>
          </div>
          <div className="flex flex-col gap-2.5 sm:flex-row">
            {user ? (
              <Link href="/platform" className={primaryClass}>
                <LayoutDashboard className="h-4 w-4" />
                {t("nav.dashboard")}
              </Link>
            ) : (
              <button
                type="button"
                onClick={() => window.dispatchEvent(new Event(OPEN_LOGIN_EVENT))}
                className={primaryClass}
              >
                <LogIn className="h-4 w-4" />
                {t("nav.login")}
              </button>
            )}
            <Link
              href="/quotes"
              className="inline-flex items-center justify-center gap-2 rounded-md border-[1.5px] border-[#141414] px-5 py-3 text-sm font-semibold transition hover:bg-[#141414] hover:text-white active:scale-[0.98]"
            >
              {t("landing.cta.quote")}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}

"use client";

import { Mail, MapPin, Phone } from "lucide-react";
import BrandLogo from "./BrandLogo";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function Footer() {
  const { t, tArray } = useTranslation();
  const platformLinks = tArray("footer.platformLinks");

  return (
    <footer id="contacto" className="mt-16 scroll-mt-20 bg-[#141414] text-white sm:mt-20">
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid gap-12 lg:grid-cols-4">
          <div className="lg:col-span-2">
            <div className="flex items-center">
              <BrandLogo className="h-9 w-auto" />
            </div>
            <p className="mt-4 max-w-md text-sm leading-relaxed text-quick-gray-light">
              {t("footer.description")}
            </p>
          </div>

          <div>
            <h4 className="font-display text-sm font-semibold uppercase tracking-wider text-white">
              {t("footer.platform")}
            </h4>
            <ul className="mt-4 space-y-3">
              {platformLinks.map((item) => (
                <li key={item}>
                  <a
                    href="#"
                    className="text-sm text-quick-gray-light transition-colors hover:text-quick-yellow"
                  >
                    {item}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h4 className="font-display text-sm font-semibold uppercase tracking-wider text-white">
              {t("footer.contact")}
            </h4>
            <ul className="mt-4 space-y-3">
              <li className="flex items-center gap-2 text-sm text-quick-gray-light">
                <Mail className="h-4 w-4 text-quick-yellow" />
                {t("footer.email")}
              </li>
              <li className="flex items-center gap-2 text-sm text-quick-gray-light">
                <Phone className="h-4 w-4 text-quick-yellow" />
                {t("footer.phone")}
              </li>
              <li className="flex items-center gap-2 text-sm text-quick-gray-light">
                <MapPin className="h-4 w-4 text-quick-yellow" />
                {t("footer.location")}
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-center justify-between gap-4 border-t border-white/10 pt-8 sm:flex-row">
          <p className="text-xs text-quick-gray-light">
            © {new Date().getFullYear()} Quick. {t("footer.rights")}
          </p>
          <div className="flex gap-6">
            <a href="#" className="text-xs text-quick-gray-light transition-colors hover:text-quick-yellow">
              {t("footer.privacy")}
            </a>
            <a href="#" className="text-xs text-quick-gray-light transition-colors hover:text-quick-yellow">
              {t("footer.terms")}
            </a>
            <a href="#" className="text-xs text-quick-gray-light transition-colors hover:text-quick-yellow">
              {t("footer.support")}
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
}

"use client";

import { LayoutDashboard, Mail, MapPin, Phone } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function Footer() {
  const { t, tArray } = useTranslation();
  const platformLinks = tArray("footer.platformLinks");

  return (
    <footer id="contacto" className="border-t border-white/5 bg-quick-gray-dark">
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid gap-12 lg:grid-cols-4">
          <div className="lg:col-span-2">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-quick-yellow">
                <LayoutDashboard className="h-5 w-5 text-quick-black" />
              </div>
              <div>
                <span className="font-display text-lg font-bold text-white">Quick</span>
                <span className="font-display text-lg font-light text-quick-yellow">
                  {" "}
                  Control Tower
                </span>
              </div>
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

        <div className="mt-12 flex flex-col items-center justify-between gap-4 border-t border-white/5 pt-8 sm:flex-row">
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

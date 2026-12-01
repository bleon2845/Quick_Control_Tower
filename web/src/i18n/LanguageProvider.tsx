"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { usePathname } from "next/navigation";
import { localizedPath, routeLocale } from "./public-routes";
import { getNestedValue, Locale, translations } from "./translations";

interface LanguageContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  onPublicRoute: boolean;
  t: (key: string) => string;
  tArray: (key: string) => string[];
}

const LanguageContext = createContext<LanguageContextValue | null>(null);
const STORAGE_KEY = "qct-locale";
export const LANGUAGE_CHANGE_EVENT = "qct:language-change";

function readStoredLocale(): Locale {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored === "en" || stored === "es" ? stored : "en";
  } catch {
    return "en";
  }
}

function writeStoredLocale(locale: Locale) {
  try {
    localStorage.setItem(STORAGE_KEY, locale);
  } catch {
    // The language still changes for this view.
  }
}

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const routed = routeLocale(usePathname());
  const [stored, setStored] = useState<Locale>("en");
  const locale = routed ?? stored;
  const onPublicRoute = routed !== null;

  useEffect(() => {
    setStored(readStoredLocale());
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  // A plain "#" link adds a history entry that Next ignores on Back and
  // Forward. Replacing it through Next's own replaceState registers it.
  useEffect(() => {
    if (!onPublicRoute) return;
    const register = () => {
      if (window.history.state === null) {
        window.history.replaceState(null, "", window.location.href);
      }
    };
    window.addEventListener("hashchange", register);
    return () => window.removeEventListener("hashchange", register);
  }, [onPublicRoute]);

  const setLocale = useCallback((next: Locale) => {
    writeStoredLocale(next);
    setStored(next);
    if (next === locale) return;
    if (routeLocale(window.location.pathname) !== null) {
      const url = new URL(window.location.href);
      url.pathname = localizedPath(next);
      window.history.pushState(null, "", `${url.pathname}${url.search}${url.hash}`);
    }
    window.dispatchEvent(new CustomEvent(LANGUAGE_CHANGE_EVENT, { detail: { from: locale, to: next } }));
  }, [locale]);

  const t = useCallback(
    (key: string) => getNestedValue(translations[locale] as Record<string, unknown>, key),
    [locale],
  );

  const tArray = useCallback(
    (key: string) => {
      const keys = key.split(".");
      let current: unknown = translations[locale];
      for (const k of keys) {
        if (current && typeof current === "object" && k in current) {
          current = (current as Record<string, unknown>)[k];
        } else {
          return [];
        }
      }
      return Array.isArray(current) ? (current as string[]) : [];
    },
    [locale],
  );

  const value = useMemo(
    () => ({ locale, setLocale, onPublicRoute, t, tArray }),
    [locale, setLocale, onPublicRoute, t, tArray],
  );

  return (
    <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
  );
}

export function useTranslation() {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error("useTranslation must be used within LanguageProvider");
  }
  return context;
}

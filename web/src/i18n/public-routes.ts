import type { Locale } from "./translations";

const PUBLIC_ROUTES: Record<Locale, string> = { en: "/", es: "/es" };

export function routeLocale(pathname: string): Locale | null {
  const clean = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  if (clean === PUBLIC_ROUTES.en) return "en";
  if (clean === PUBLIC_ROUTES.es) return "es";
  return null;
}

export function localizedPath(locale: Locale): string {
  return PUBLIC_ROUTES[locale];
}

import type { Metadata } from "next";
import type { Locale } from "@/i18n/translations";
import { localizedPath } from "@/i18n/public-routes";
import { SITE_URL } from "@/shared/config/site";
import { translations } from "@/i18n/translations";

const OG_ALT = {
  en: "Quick: The Control Tower Behind Your Freight",
  es: "Quick: La torre de control detrás de tu carga",
} as const;

export function publicMetadata(locale: Locale): Metadata {
  const copy = translations[locale].meta;
  const path = localizedPath(locale);
  const pageUrl = `${SITE_URL}${path}`;
  const imagePath = locale === "en" ? "/images/landing/og-en.jpg" : "/images/landing/og-es.jpg";
  const imageUrl = `${SITE_URL}${imagePath}`;
  return {
    title: { absolute: copy.title },
    description: copy.description,
    alternates: {
      canonical: pageUrl,
      languages: {
        en: `${SITE_URL}/`,
        es: `${SITE_URL}/es`,
        "x-default": `${SITE_URL}/`,
      },
    },
    openGraph: {
      title: copy.title,
      description: copy.description,
      url: pageUrl,
      siteName: "Quick Control Tower",
      type: "website",
      locale: locale === "en" ? "en_US" : "es_US",
      alternateLocale: locale === "en" ? ["es_US"] : ["en_US"],
      images: [{
        url: imageUrl,
        width: 1200,
        height: 630,
        type: "image/jpeg",
        alt: OG_ALT[locale],
      }],
    },
    twitter: {
      card: "summary_large_image",
      title: copy.title,
      description: copy.description,
      images: [{ url: imageUrl, alt: OG_ALT[locale] }],
    },
  };
}

export function publicHead(locale: Locale) {
  const copy = translations[locale].meta;
  const path = localizedPath(locale);
  const imagePath = locale === "en" ? "/images/landing/og-en.jpg" : "/images/landing/og-es.jpg";
  return {
    title: copy.title,
    description: copy.description,
    canonical: `${SITE_URL}${path}`,
    image: `${SITE_URL}${imagePath}`,
    imageAlt: OG_ALT[locale],
    locale: locale === "en" ? "en_US" : "es_US",
    alternateLocale: locale === "en" ? "es_US" : "en_US",
  };
}

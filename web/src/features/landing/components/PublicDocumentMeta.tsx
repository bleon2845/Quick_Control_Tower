"use client";

import { useEffect } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { routeLocale } from "@/i18n/public-routes";
import { publicHead } from "@/features/landing/metadata";

function setContent(selector: string, content: string) {
  const node = document.querySelector(selector);
  if (node) node.setAttribute("content", content);
}

/** Keeps the public head in step with a language change that does not reload the page. */
export function PublicDocumentMeta() {
  const { locale } = useTranslation();

  useEffect(() => {
    if (routeLocale(window.location.pathname) === null) return;
    const head = publicHead(locale);
    document.title = head.title;
    setContent('meta[name="description"]', head.description);
    const canonical = document.querySelector('link[rel="canonical"]');
    if (canonical) canonical.setAttribute("href", head.canonical);
    setContent('meta[property="og:title"]', head.title);
    setContent('meta[property="og:description"]', head.description);
    setContent('meta[property="og:url"]', head.canonical);
    setContent('meta[property="og:locale"]', head.locale);
    setContent('meta[property="og:locale:alternate"]', head.alternateLocale);
    setContent('meta[property="og:image"]', head.image);
    setContent('meta[property="og:image:alt"]', head.imageAlt);
    setContent('meta[property="og:image:secure_url"]', head.image);
    setContent('meta[name="twitter:title"]', head.title);
    setContent('meta[name="twitter:description"]', head.description);
    setContent('meta[name="twitter:image"]', head.image);
    setContent('meta[name="twitter:image:alt"]', head.imageAlt);
  }, [locale]);

  return null;
}

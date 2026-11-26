"use client";

import { useEffect } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";

function setMeta(selector: string, content: string) {
  const node = document.querySelector(selector);
  if (node) node.setAttribute("content", content);
}

/** Title, description and Open Graph follow the public-page language. */
export function PublicDocumentMeta() {
  const { t } = useTranslation();

  useEffect(() => {
    const title = t("meta.title");
    const description = t("meta.description");
    document.title = title;
    setMeta('meta[name="description"]', description);
    setMeta('meta[property="og:title"]', title);
    setMeta('meta[property="og:description"]', description);
  }, [t]);

  return null;
}

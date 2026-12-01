import { SITE_URL } from "@/shared/config/site";

const STRUCTURED_DATA = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://quick.us/#organization",
      name: "Quick",
      url: "https://quick.us/",
    },
    {
      "@type": "WebSite",
      "@id": `${SITE_URL}/#website`,
      url: `${SITE_URL}/`,
      name: "Quick Control Tower",
      inLanguage: ["en", "es"],
      publisher: { "@id": "https://quick.us/#organization" },
    },
  ],
};

export function structuredDataJson(): string {
  return JSON.stringify(STRUCTURED_DATA).replace(/</g, "\\u003c");
}

import dynamic from "next/dynamic";

export { QuoteOverlay, QuoteSessionProvider, useQuoteSession } from "@/features/quotes/quote-session";
export { default as PublicQuotePage, GrafitoQuoteRequest } from "@/features/quotes/components/QuoteRequestForm";
export { default as QuotePageHeader } from "@/features/quotes/components/QuotePageHeader";

/** Loaded only when the platform form renders, so public pages do not receive the preparer list. */
export const CabinaQuoteRequest = dynamic(() =>
  import("@/features/quotes/components/CabinaQuoteRequest").then((mod) => mod.CabinaQuoteRequest),
);

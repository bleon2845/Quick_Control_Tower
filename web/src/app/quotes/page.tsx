import type { Metadata } from "next";
import { GrafitoQuoteRequest, QuotePageHeader } from "@/features/quotes";

export const metadata: Metadata = {
  title: "Request a Quote | Quick.us",
  description:
    "Tell us where your freight is going. Three short steps, no account needed. Quotes stay valid for 72 hours.",
};

export default function QuotesPage() {
  return (
    <main>
      <QuotePageHeader />
      <GrafitoQuoteRequest />
    </main>
  );
}

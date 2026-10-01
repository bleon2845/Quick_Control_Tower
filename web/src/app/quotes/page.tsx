import type { Metadata } from "next";
import Header from "@/components/Header";
import PublicQuotePage from "@/components/quotes/PublicQuotePage";

export const metadata: Metadata = {
  title: "Request a Quote | Quick.us",
  description:
    "Tell us where your freight is going. Three short steps, no account needed. Quotes stay valid for 72 hours.",
};

export default function QuotesPage() {
  return (
    <main>
      <Header />
      <PublicQuotePage />
    </main>
  );
}

import type { Metadata } from "next";
import Header from "@/components/Header";
import { QuoteContactNotice } from "@/features/quotes/components/QuoteContactNotice";

export const metadata: Metadata = {
  title: "Request a Quote | Quick.us",
  description:
    "Contact the Quick team to request a freight quote.",
};

export default function QuotesPage() {
  return (
    <main>
      <Header />
      <QuoteContactNotice />
    </main>
  );
}

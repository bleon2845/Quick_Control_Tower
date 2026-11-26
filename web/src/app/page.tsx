import type { Metadata } from "next";
import { QuoteFab } from "@/features/landing/components/QuoteFab";
import { PublicDocumentMeta } from "@/features/landing/components/PublicDocumentMeta";
import {
  AgentsSection,
  BenefitsSection,
  Hero,
  IntegrationsSection,
  LandingFrame,
  ModuleSections,
  ModulesGrid,
  PlatformSection,
  PublicFooter,
  PublicTopBar,
  TeamSection,
  TransportationSection,
} from "@/features/landing";
import { QuoteOverlay, QuoteSessionProvider } from "@/features/quotes/quote-session";
import { translations } from "@/i18n/translations";

export const metadata: Metadata = {
  title: translations.en.meta.title,
  description: translations.en.meta.description,
  openGraph: {
    title: translations.en.meta.title,
    description: translations.en.meta.description,
    locale: "en_US",
    alternateLocale: ["es_ES"],
    type: "website",
    siteName: "Quick Control Tower",
  },
};

export default function Home() {
  return (
    <QuoteSessionProvider>
    <main data-theme="grafito" className="qct-public relative min-h-screen overflow-x-hidden bg-grafito-ink font-plex text-grafito-d1">
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 bg-[linear-gradient(rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.05)_1px,transparent_1px)] bg-[length:28px_28px]"
      />
      <PublicDocumentMeta />
      <PublicTopBar />
      <LandingFrame>
        <Hero />
        <PlatformSection />
        <IntegrationsSection />
        <BenefitsSection />
        <ModulesGrid />
        <ModuleSections />
        <TransportationSection />
        <AgentsSection />
        <TeamSection />
      </LandingFrame>
      <div className="relative z-[1]">
        <PublicFooter />
      </div>
      <QuoteFab />
      <QuoteOverlay />
    </main>
    </QuoteSessionProvider>
  );
}

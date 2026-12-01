import { QuoteOverlay, QuoteSessionProvider } from "@/features/quotes";
import { AnalyticsProvider } from "@/features/landing/analytics/AnalyticsProvider";
import { LandingDocumentLang } from "@/features/landing/components/LandingDocumentLang";
import { PublicDocumentMeta } from "@/features/landing/components/PublicDocumentMeta";
import { SkipLink } from "@/features/landing/components/SkipLink";
import { AgentsSection } from "@/features/landing/components/AgentsSection";
import { BenefitsSection } from "@/features/landing/components/BenefitsSection";
import { EcosystemSection } from "@/features/landing/components/EcosystemSection";
import { FaqSection } from "@/features/landing/components/FaqSection";
import { Hero } from "@/features/landing/components/Hero";
import { IntegrationsSection } from "@/features/landing/components/IntegrationsSection";
import { LandingFrame } from "@/features/landing/components/LandingFrame";
import { ModuleSection } from "@/features/landing/components/ModuleSection";
import { PlatformSection } from "@/features/landing/components/PlatformSection";
import { PublicFooter } from "@/features/landing/components/PublicFooter";
import { PublicTopBar } from "@/features/landing/components/PublicTopBar";
import { TeamSection } from "@/features/landing/components/TeamSection";
import { TransportationSection } from "@/features/landing/components/TransportationSection";
import { structuredDataJson } from "@/features/landing/structured-data";

export function LandingPage() {
  return (
    <QuoteSessionProvider>
      <LandingDocumentLang>
        <AnalyticsProvider>
          <div
            aria-hidden
            className="pointer-events-none fixed inset-0 bg-[linear-gradient(rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.05)_1px,transparent_1px)] bg-[length:28px_28px]"
          />
          <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: structuredDataJson() }} />
          <PublicDocumentMeta />
          <SkipLink />
          <PublicTopBar />
          <main id="contenido" tabIndex={-1} className="outline-none">
            <LandingFrame>
              <Hero />
              <EcosystemSection />
              <TransportationSection />
              <ModuleSection id="m-wh" />
              <BenefitsSection />
              <PlatformSection />
              <ModuleSection id="m-kpi" />
              <ModuleSection id="m-fin" />
              <ModuleSection id="m-com" />
              <AgentsSection />
              <IntegrationsSection />
              <TeamSection />
              <FaqSection />
            </LandingFrame>
          </main>
          <div className="relative z-[1]">
            <PublicFooter />
          </div>
          <QuoteOverlay />
        </AnalyticsProvider>
      </LandingDocumentLang>
    </QuoteSessionProvider>
  );
}

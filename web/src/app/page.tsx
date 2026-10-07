import Header from "@/components/Header";
import Hero from "@/components/Hero";
import ModulesShowcase from "@/components/landing/ModulesShowcase";
import Features from "@/components/Features";
import Integrations from "@/components/Integrations";
import Benefits from "@/components/Benefits";
import CtaBand from "@/components/landing/CtaBand";
import Footer from "@/components/Footer";

export default function Home() {
  return (
    <main className="qct-public bg-ledger-paper text-ledger-ink">
      <Header />
      <Hero />
      <ModulesShowcase />
      <Features />
      <Integrations />
      <Benefits />
      <CtaBand />
      <Footer />
    </main>
  );
}

import type { Metadata } from "next";
import { LandingPage } from "@/features/landing/LandingPage";
import { publicMetadata } from "@/features/landing/metadata";

export const metadata: Metadata = publicMetadata("es");

export default function SpanishHome() {
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: 'document.documentElement.lang="es"' }} />
      <LandingPage />
    </>
  );
}

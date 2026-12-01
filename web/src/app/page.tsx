import type { Metadata } from "next";
import { LandingPage } from "@/features/landing/LandingPage";
import { publicMetadata } from "@/features/landing/metadata";

export const metadata: Metadata = publicMetadata("en");

export default function Home() {
  return <LandingPage />;
}

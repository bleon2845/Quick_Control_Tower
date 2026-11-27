import { notFound } from "next/navigation";
import { DesignGallery } from "@/features/platform/components/DesignGallery";

export default function DesignSystemPage() {
  if (process.env.NODE_ENV === "production") notFound();
  return <DesignGallery />;
}

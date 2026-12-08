"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { QLoader } from "@/shared/ui/q-loader";

type PageLoaderProps = {
  module: string;
};

/** Primera carga, centrada en el área de contenido. No cubre la barra ni las pestañas. */
export function PageLoader({ module }: PageLoaderProps) {
  const { t } = useTranslation();
  const label = t("common.loadingModule").replaceAll("{module}", module);

  return (
    <div className="flex min-h-[320px] items-center justify-center">
      <QLoader size="lg" label={label} />
    </div>
  );
}

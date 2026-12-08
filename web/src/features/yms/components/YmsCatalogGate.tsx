"use client";

import type { ReactNode } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { YmsApiError } from "@/features/yms/model/types";
import { useDelayedLoading } from "@/shared/hooks/use-delayed-loading";
import { PageLoader } from "@/shared/ui/page-loader";
import { EmptyState, ErrorState } from "@/shared/ui/state-message";

/** Subconjunto de UseQueryResult que necesita la compuerta. */
export type CatalogQuery = {
  isPending: boolean;
  isError: boolean;
  error: unknown;
  data?: readonly unknown[];
  refetch: () => unknown;
};

type YmsCatalogGateProps = {
  /** Catálogo de sitios: siempre se resuelve antes de mostrar el contenido. */
  sites: CatalogQuery;
  /** Catálogo de clientes (solo cuando la página lo usa). */
  clients?: CatalogQuery;
  /** Marcador de carga alternativo (por defecto, PageLoader). */
  loadingFallback?: ReactNode;
  children: ReactNode;
};

type GateState =
  | { kind: "loading" }
  | { kind: "unavailable" }
  | { kind: "notConfigured" }
  | { kind: "error"; query: CatalogQuery }
  | { kind: "noSites" }
  | { kind: "ready" };

function apiError(query: CatalogQuery): YmsApiError | null {
  return query.isError && query.error instanceof YmsApiError ? query.error : null;
}

function isNotConfigured(error: YmsApiError | null): boolean {
  return (
    error?.status === 403 &&
    (error.code === "yms_client_not_configured" ||
      error.detail.includes("yms_client_not_configured"))
  );
}

/** Decide qué mostrar según el estado de los catálogos (503 > 403 > otro error > carga > vacío). */
export function resolveCatalogGate(sites: CatalogQuery, clients?: CatalogQuery): GateState {
  const queries = clients ? [sites, clients] : [sites];
  for (const query of queries) {
    if (apiError(query)?.status === 503) return { kind: "unavailable" };
  }
  for (const query of queries) {
    if (isNotConfigured(apiError(query))) return { kind: "notConfigured" };
  }
  for (const query of queries) {
    if (query.isError) return { kind: "error", query };
  }
  if (queries.some((query) => query.isPending)) return { kind: "loading" };
  if ((sites.data ?? []).length === 0) return { kind: "noSites" };
  return { kind: "ready" };
}

export function YmsCatalogGate({ sites, clients, loadingFallback, children }: YmsCatalogGateProps) {
  const { t } = useTranslation();
  const state = resolveCatalogGate(sites, clients);
  const showLoader = useDelayedLoading(state.kind === "loading");

  if (showLoader && (state.kind === "loading" || state.kind === "ready")) {
    return <>{loadingFallback ?? <PageLoader module="Yard & Docks" />}</>;
  }

  switch (state.kind) {
    case "loading":
      return null;
    case "unavailable":
      return <EmptyState title={t("yms.unavailableTitle")} detail={t("yms.migrationsMissing")} />;
    case "notConfigured":
      return <EmptyState title={t("yms.notConfiguredTitle")} detail={t("yms.notConfigured")} />;
    case "error":
      return (
        <ErrorState
          title={t("yms.catalogError")}
          detail={state.query.error instanceof Error ? state.query.error.message : t("yms.catalogError")}
          retryLabel={t("yms.retry")}
          onRetry={() => void state.query.refetch()}
        />
      );
    case "noSites":
      return <EmptyState title={t("yms.noSitesTitle")} detail={t("yms.noSites")} />;
    case "ready":
      return <>{children}</>;
  }
}

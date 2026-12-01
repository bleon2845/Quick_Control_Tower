"use client";

import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { ReceivingChrome } from "@/features/warehouse/components/ReceivingChrome";
import { ReceivingLinesTable } from "@/features/warehouse/components/receiving-columns";
import { useReceiving } from "@/features/warehouse/hooks/useReceiving";
import { formatOperationalDate } from "@/features/warehouse/model/format";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";

export function ReceivingReceiptsPage() {
  const { t, locale } = useTranslation();
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const board = useReceiving();

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const data = board.data;

  return (
    <ReceivingChrome
      title={t("receiving.receipts.title")}
      subtitle={t("receiving.receipts.subtitle")}
      dataAsOfLabel={data ? t("receiving.dashboard.dataAsOf") : undefined}
      dataAsOf={data ? formatOperationalDate(data.measured_on, locale) : undefined}
    >
      {board.isLoading && !data ? <BlockSkeleton /> : null}
      {board.error && !data ? (
        <ErrorState
          title={t("receiving.dashboard.loadError")}
          detail={t("receiving.dashboard.emptyNext")}
          retryLabel={t("receiving.dashboard.retry")}
          onRetry={() => board.refetch()}
        />
      ) : null}
      {data ? <ReceivingLinesTable rows={data.rows} /> : null}
    </ReceivingChrome>
  );
}

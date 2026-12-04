import { Suspense } from "react";
import { YmsSettingsPage } from "@/features/yms";
import { BlockSkeleton } from "@/shared/ui/state-message";

export default function WarehouseYmsSettingsPage() {
  return (
    <Suspense fallback={<BlockSkeleton />}>
      <YmsSettingsPage />
    </Suspense>
  );
}

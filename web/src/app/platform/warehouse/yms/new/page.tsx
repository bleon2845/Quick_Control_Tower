import { Suspense } from "react";
import { YmsNewPage } from "@/features/yms";
import { BlockSkeleton } from "@/shared/ui/state-message";

export default function WarehouseYmsNewPage() {
  return (
    <Suspense fallback={<BlockSkeleton />}>
      <YmsNewPage />
    </Suspense>
  );
}

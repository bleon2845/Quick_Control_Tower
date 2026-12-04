import { Suspense } from "react";
import { YmsBoardPage } from "@/features/yms";
import { BlockSkeleton } from "@/shared/ui/state-message";

export default function WarehouseYmsPage() {
  return (
    <Suspense fallback={<BlockSkeleton />}>
      <YmsBoardPage />
    </Suspense>
  );
}

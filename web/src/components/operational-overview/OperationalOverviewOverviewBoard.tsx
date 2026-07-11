"use client";

import { memo } from "react";
import OperationalOverviewSectionCard from "@/components/operational-overview/OperationalOverviewSectionCard";
import type {
  OperationalOverviewOverview,
  OperationalOverviewSectionKey,
} from "@/types/operational-overview";

type OperationalOverviewOverviewBoardProps = {
  overview: OperationalOverviewOverview;
};

const SECTION_ORDER: OperationalOverviewSectionKey[] = [
  "unprocessed",
  "in_process",
  "finished",
];

function OperationalOverviewOverviewBoardInner({ overview }: OperationalOverviewOverviewBoardProps) {
  const sectionsByKey = new Map(overview.sections.map((section) => [section.key, section]));

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      {SECTION_ORDER.map((key) => {
        const section = sectionsByKey.get(key);
        if (!section) return null;
        return <OperationalOverviewSectionCard key={key} section={section} />;
      })}
    </div>
  );
}

export default memo(OperationalOverviewOverviewBoardInner);

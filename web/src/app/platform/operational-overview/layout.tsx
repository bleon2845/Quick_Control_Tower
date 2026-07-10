import OperationalOverviewModuleFrame from "@/components/operational-overview/OperationalOverviewModuleFrame";

export default function OperationalOverviewLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <OperationalOverviewModuleFrame>{children}</OperationalOverviewModuleFrame>;
}

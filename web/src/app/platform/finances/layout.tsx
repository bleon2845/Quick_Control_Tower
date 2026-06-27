import FinanceModuleFrame from "@/components/finance/FinanceModuleFrame";

export default function FinancesLayout({ children }: { children: React.ReactNode }) {
  return <FinanceModuleFrame>{children}</FinanceModuleFrame>;
}

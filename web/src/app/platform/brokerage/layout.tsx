import BrokerageModuleFrame from "@/components/brokerage/BrokerageModuleFrame";

export default function BrokerageLayout({ children }: { children: React.ReactNode }) {
  return <BrokerageModuleFrame>{children}</BrokerageModuleFrame>;
}

import { redirect } from "next/navigation";

export default function FinancesIndexPage() {
  redirect("/platform/finances/dashboard");
}

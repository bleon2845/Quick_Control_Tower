import { PREPARER_EMAILS } from "@/features/quotes/model/preparer-emails";
import PublicQuotePage from "@/features/quotes/components/QuoteRequestForm";

type CabinaQuoteRequestProps = Omit<Parameters<typeof PublicQuotePage>[0], "variant" | "preparerEmails">;

export function CabinaQuoteRequest(props: CabinaQuoteRequestProps) {
  return <PublicQuotePage {...props} variant="platform" preparerEmails={PREPARER_EMAILS} />;
}

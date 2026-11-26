"use client";

import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import { QuoteView } from "@/features/quotes/QuoteView";

type QuoteSessionValue = {
  quoteOpen: boolean;
  openQuote: () => void;
  closeQuote: () => void;
};

const QuoteSessionContext = createContext<QuoteSessionValue | null>(null);

export function QuoteSessionProvider({ children }: { children: ReactNode }) {
  const [quoteOpen, setQuoteOpen] = useState(false);
  const value = useMemo<QuoteSessionValue>(() => ({
    quoteOpen,
    openQuote: () => setQuoteOpen(true),
    closeQuote: () => setQuoteOpen(false),
  }), [quoteOpen]);

  return <QuoteSessionContext.Provider value={value}>{children}</QuoteSessionContext.Provider>;
}

export function useQuoteSession() {
  const value = useContext(QuoteSessionContext);
  if (!value) {
    throw new Error("QuoteSession is missing");
  }
  return value;
}

export function QuoteOverlay() {
  const { quoteOpen, closeQuote } = useQuoteSession();
  return <QuoteView open={quoteOpen} onClose={closeQuote} />;
}

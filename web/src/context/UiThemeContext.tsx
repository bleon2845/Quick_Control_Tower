"use client";

import { createContext, useContext, type ReactNode } from "react";

export type UiTheme = "dark" | "ledger";

const UiThemeContext = createContext<UiTheme>("dark");

export function UiThemeProvider({
  theme,
  children,
}: {
  theme: UiTheme;
  children: ReactNode;
}) {
  return <UiThemeContext.Provider value={theme}>{children}</UiThemeContext.Provider>;
}

export function useUiTheme(): UiTheme {
  return useContext(UiThemeContext);
}

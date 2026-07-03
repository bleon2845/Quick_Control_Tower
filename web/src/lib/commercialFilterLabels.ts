import type { Locale } from "@/i18n/translations";
import type { FreqCode } from "@/types/commercial";

const ENGLISH_MONTHS = [
  "",
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

const SPANISH_MONTHS = [
  "",
  "Enero",
  "Febrero",
  "Marzo",
  "Abril",
  "Mayo",
  "Junio",
  "Julio",
  "Agosto",
  "Septiembre",
  "Octubre",
  "Noviembre",
  "Diciembre",
] as const;

export function displayCommercialAllOption(locale: Locale, allLabel: string): string {
  return locale === "es" ? "Todos" : allLabel;
}

export function displayCommercialMonthOption(value: string, locale: Locale, allLabel: string): string {
  if (value === "Todos") return displayCommercialAllOption(locale, allLabel);
  const idx = ENGLISH_MONTHS.findIndex((month) => month === value);
  if (idx > 0 && locale === "es") return SPANISH_MONTHS[idx];
  return value;
}

export function displayCommercialDayOption(value: string, locale: Locale, allLabel: string): string {
  if (value === "Todos") return displayCommercialAllOption(locale, allLabel);
  return value;
}

export function displayCommercialYearOption(value: string, locale: Locale, allLabel: string): string {
  if (value === "Todos") return displayCommercialAllOption(locale, allLabel);
  return value;
}

const FREQ_LABEL_KEYS: Record<FreqCode, "freqDay" | "freqWeek" | "freqMonth" | "freqYear"> = {
  D: "freqDay",
  W: "freqWeek",
  M: "freqMonth",
  Y: "freqYear",
};

export function commercialFreqLabelKey(value: FreqCode): "freqDay" | "freqWeek" | "freqMonth" | "freqYear" {
  return FREQ_LABEL_KEYS[value];
}

/** Formatting helpers that always use the site timezone from the API. */

export function formatInSiteZone(
  iso: string | Date,
  timeZone: string,
  options: Intl.DateTimeFormatOptions,
  locale: string,
): string {
  const value = typeof iso === "string" ? new Date(iso) : iso;
  return new Intl.DateTimeFormat(locale, { timeZone, ...options }).format(value);
}

export function formatSiteTime(iso: string, timeZone: string, locale: string): string {
  return formatInSiteZone(iso, timeZone, { hour: "2-digit", minute: "2-digit", hour12: false }, locale);
}

export function formatSiteDate(iso: string, timeZone: string, locale: string): string {
  return formatInSiteZone(iso, timeZone, { month: "short", day: "numeric" }, locale);
}

export function formatSiteDateLong(iso: string | Date, timeZone: string, locale: string): string {
  return formatInSiteZone(
    iso,
    timeZone,
    { weekday: "long", month: "short", day: "numeric", year: "numeric" },
    locale,
  );
}

export function formatSiteDateTimeRange(
  startIso: string,
  endIso: string,
  timeZone: string,
  locale: string,
): string {
  const start = formatInSiteZone(
    startIso,
    timeZone,
    {
      weekday: "short",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    },
    locale,
  );
  const end = formatSiteTime(endIso, timeZone, locale);
  return `${start}–${end}`;
}

export function todayInSiteZone(timeZone: string): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const year = parts.find((part) => part.type === "year")?.value ?? "1970";
  const month = parts.find((part) => part.type === "month")?.value ?? "01";
  const day = parts.find((part) => part.type === "day")?.value ?? "01";
  return `${year}-${month}-${day}`;
}

function zonedParts(iso: string, timeZone: string): Record<string, string> {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(iso));
  return Object.fromEntries(parts.map((part) => [part.type, part.value]));
}

/** Hora local del sitio en formato HH:mm (24 h). */
export function siteClockTime(iso: string, timeZone: string): string {
  const p = zonedParts(iso, timeZone);
  return `${p.hour}:${p.minute}`;
}

/** Fecha local del sitio en formato YYYY-MM-DD. */
export function siteCalendarDay(iso: string, timeZone: string): string {
  const p = zonedParts(iso, timeZone);
  return `${p.year}-${p.month}-${p.day}`;
}

/** Shift a YYYY-MM-DD calendar day (already in site zone). */
export function shiftSiteDay(day: string, deltaDays: number): string {
  const [year, month, dayNum] = day.split("-").map(Number);
  const utc = new Date(Date.UTC(year, month - 1, dayNum + deltaDays));
  return utc.toISOString().slice(0, 10);
}

export function fillTemplate(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? ""));
}

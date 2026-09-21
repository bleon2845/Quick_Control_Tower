const COLOMBIA_TZ = "America/Bogota";

export function formatLastSyncDateTime(
  iso: string | null | undefined,
  locale: string,
): string | null {
  if (!iso) return null;
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) return iso;
  return new Date(ms).toLocaleString(locale === "es" ? "es-CO" : "en-US", {
    timeZone: COLOMBIA_TZ,
    year: "numeric",
    month: "numeric",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
  });
}

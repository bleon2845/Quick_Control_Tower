/**
 * Normaliza entrada de búsqueda a APT-YY-NNNNN.
 * Acepta APT-26-00050, APT-26-50, 00050, 50.
 */
export function normalizeAppointmentNumber(
  raw: string,
  siteYear: number,
): string | null {
  const cleaned = raw.trim().toUpperCase().replace(/\s+/g, "");
  if (!cleaned) return null;

  const yy = String(siteYear % 100).padStart(2, "0");

  const full = /^APT-(\d{2})-(\d+)$/.exec(cleaned);
  if (full) {
    const seq = Number(full[2]);
    if (!Number.isFinite(seq) || seq < 1 || seq > 99_999) return null;
    return `APT-${full[1]}-${String(seq).padStart(5, "0")}`;
  }

  const prefixed = /^APT-?(\d+)$/.exec(cleaned);
  if (prefixed) {
    const seq = Number(prefixed[1]);
    if (!Number.isFinite(seq) || seq < 1 || seq > 99_999) return null;
    return `APT-${yy}-${String(seq).padStart(5, "0")}`;
  }

  if (/^\d+$/.test(cleaned)) {
    const seq = Number(cleaned);
    if (!Number.isFinite(seq) || seq < 1 || seq > 99_999) return null;
    return `APT-${yy}-${String(seq).padStart(5, "0")}`;
  }

  return null;
}

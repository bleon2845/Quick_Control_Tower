const MEASUREMENT_ID = /^G-[A-Z0-9]+$/;

function isQuickPrivacyUrl(value) {
  if (typeof value !== "string") return false;
  const trimmed = value.trim();
  if (!trimmed) return false;
  let url;
  try {
    url = new URL(trimmed);
  } catch {
    return false;
  }
  if (url.protocol !== "https:") return false;
  if (url.username || url.password) return false;
  const host = url.hostname.toLowerCase().replace(/\.$/, "");
  return host === "quick.us" || host.endsWith(".quick.us");
}

function readMeasurement(id, privacyUrl) {
  const measurementId = typeof id === "string" ? id.trim() : "";
  const privacy = typeof privacyUrl === "string" ? privacyUrl.trim() : "";
  if (!MEASUREMENT_ID.test(measurementId)) return null;
  if (!isQuickPrivacyUrl(privacy)) return null;
  return { id: measurementId, privacyUrl: privacy };
}

module.exports = { isQuickPrivacyUrl, readMeasurement };

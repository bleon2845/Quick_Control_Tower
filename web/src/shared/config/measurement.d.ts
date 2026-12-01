export function isQuickPrivacyUrl(value: string): boolean;

export function readMeasurement(
  id?: string,
  privacyUrl?: string,
): { id: string; privacyUrl: string } | null;

import type { AnalyticsLanguage } from "@/features/landing/analytics/events";
import { documentLanguage, track } from "@/features/landing/analytics/events";

type VitalMetric = { id: string; name: string; value: number; rating: string };

const NAMES = ["LCP", "INP", "CLS", "TTFB"] as const;
type VitalName = (typeof NAMES)[number];

type StoredVital = {
  id: string;
  name: VitalName;
  value: number;
  rating: string;
  sent: boolean;
};

const stored = new Map<VitalName, StoredVital>();
let stopped = false;

function isVital(name: string): name is VitalName {
  return NAMES.includes(name as VitalName);
}

function rounded(name: VitalName, value: number) {
  if (name === "CLS") return Math.round(value * 1000) / 1000;
  return Math.round(value);
}

export function noteVital(metric: VitalMetric, granted: boolean) {
  if (stopped || !isVital(metric.name) || !documentLanguage()) return;
  const value = rounded(metric.name, metric.value);
  const previous = stored.get(metric.name);
  if (previous && previous.value === value) return;
  const alreadySent = previous?.sent ?? false;
  stored.set(metric.name, {
    id: metric.id,
    name: metric.name,
    value,
    rating: metric.rating,
    sent: alreadySent,
  });
  if (!granted) return;
  sendStored(metric.name, alreadySent);
}

export function flushVitals() {
  for (const name of NAMES) {
    const vital = stored.get(name);
    if (!vital || vital.sent) continue;
    sendStored(name, false);
  }
}

/** Ends the measurement of this document. Only a full page load starts it again. */
export function stopVitals() {
  stopped = true;
  stored.clear();
}

function sendStored(name: VitalName, update: boolean) {
  const vital = stored.get(name);
  const loadLanguage: AnalyticsLanguage | null = documentLanguage();
  if (!vital || !loadLanguage) return;
  const sent = track({
    name: "web_vital",
    params: {
      metric_name: vital.name,
      metric_value: vital.value,
      metric_rating: vital.rating,
      language: loadLanguage,
      ...(update ? { metric_update: true as const } : {}),
    },
  }, loadLanguage);
  if (sent) vital.sent = true;
}

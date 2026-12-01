import { readMeasurement } from "@/shared/config/measurement.js";

export function measurementConfig() {
  return readMeasurement(
    process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID,
    process.env.NEXT_PUBLIC_PRIVACY_URL,
  );
}

import { echarts } from "@/components/kpi/charts/echartsCore";

let usaMapRegistered = false;
let usaMapPromise: Promise<boolean> | null = null;

/** Register ECharts USA map once (GeoJSON from `/geo/usa.json`). */
export async function ensureUsaMapRegistered(): Promise<boolean> {
  if (usaMapRegistered) return true;
  if (usaMapPromise) return usaMapPromise;

  usaMapPromise = (async () => {
    try {
      const res = await fetch("/geo/usa.json");
      if (!res.ok) return false;
      const geoJson = await res.json();
      echarts.registerMap("USA", geoJson);
      usaMapRegistered = true;
      return true;
    } catch {
      return false;
    }
  })();

  return usaMapPromise;
}

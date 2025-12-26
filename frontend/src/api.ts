export type ConfidenceLevel = "low" | "nominal" | "high";

export type Satellite = "SNPP" | "NOAA20";

export interface FireDetection {
  id: number;
  lat: number;
  lon: number;
  acq_date: string;
  acq_time: string;
  frp: number;
  confidence: ConfidenceLevel | string;
  satellite: Satellite | string;
  source: string;
  state?: string | null;
  district?: string | null;
  created_at: string;
}

export interface FiresResponse {
  total: number;
  items: FireDetection[];
}

export interface DailyStat {
  date: string;
  fire_count: number;
  frp_sum: number;
  frp_avg: number;
}

export interface DistrictStat {
  district: string;
  fire_count: number;
  frp_sum: number;
}

export interface Filters {
  start: string;
  end: string;
  state: "Punjab" | "Haryana" | "Both" | "";
  min_frp: number;
  confidence: ConfidenceLevel | "";
  satellite: "SNPP" | "NOAA20" | "ALL";
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

function buildQuery(filters: Filters, extra: Record<string, string | number | undefined> = {}): string {
  const params = new URLSearchParams();
  if (filters.start) params.set("start", filters.start);
  if (filters.end) params.set("end", filters.end);
  if (filters.state && filters.state !== "Both") params.set("state", filters.state);
  if (filters.min_frp > 0) params.set("min_frp", String(filters.min_frp));
  if (filters.confidence) params.set("confidence", filters.confidence);
  if (filters.satellite && filters.satellite !== "ALL") params.set("satellite", filters.satellite);

  Object.entries(extra).forEach(([key, value]) => {
    if (value !== undefined) {
      params.set(key, String(value));
    }
  });

  return params.toString();
}

export async function fetchFires(filters: Filters, limit = 1000, offset = 0): Promise<FiresResponse> {
  const query = buildQuery(filters, { limit, offset });
  const res = await fetch(`${API_BASE_URL}/fires?${query}`);
  if (!res.ok) {
    throw new Error("Failed to fetch fires");
  }
  return res.json();
}

export async function fetchDailyStats(filters: Filters): Promise<DailyStat[]> {
  const query = buildQuery(filters);
  const res = await fetch(`${API_BASE_URL}/stats/daily?${query}`);
  if (!res.ok) {
    throw new Error("Failed to fetch daily stats");
  }
  return res.json();
}

export async function fetchDistrictStats(filters: Filters, top = 10): Promise<DistrictStat[]> {
  const query = buildQuery(filters, { top });
  const res = await fetch(`${API_BASE_URL}/stats/districts?${query}`);
  if (!res.ok) {
    throw new Error("Failed to fetch district stats");
  }
  return res.json();
}

export async function downloadGeoJSON(filters: Filters): Promise<Blob> {
  const query = buildQuery(filters, { limit: 20000 });
  const res = await fetch(`${API_BASE_URL}/fires/geojson?${query}`);
  if (!res.ok) {
    throw new Error("Failed to download GeoJSON");
  }
  return res.blob();
}

export async function ingestFromFirms(filters: Filters): Promise<{ inserted: number; mode: string }> {
  const params = new URLSearchParams();
  if (filters.start) params.set("start", filters.start);
  if (filters.end) params.set("end", filters.end);
  // Backend accepts SNPP | NOAA20 | ALL
  params.set("satellite", filters.satellite || "ALL");
  params.set("reset", "true");

  const res = await fetch(`${API_BASE_URL}/ingest?${params.toString()}`, {
    method: "POST"
  });
  if (!res.ok) {
    throw new Error("Ingest from FIRMS failed");
  }
  return res.json();
}



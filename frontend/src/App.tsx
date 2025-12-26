import React, { useEffect, useMemo, useState } from "react";
import {
  DailyStat,
  DistrictStat,
  Filters,
  FireDetection,
  fetchDailyStats,
  fetchDistrictStats,
  fetchFires,
  downloadGeoJSON,
  ingestFromFirms
} from "./api";
import { MapContainer, TileLayer, CircleMarker, Popup } from "react-leaflet";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
  BarChart,
  Bar
} from "recharts";

function getDefaultDates(): { start: string; end: string } {
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - 6);
  const toStr = (d: Date) => d.toISOString().slice(0, 10);
  return { start: toStr(start), end: toStr(end) };
}

const initialFilters: Filters = {
  ...getDefaultDates(),
  state: "Both",
  min_frp: 0,
  confidence: "",
  satellite: "ALL"
};

const App: React.FC = () => {
  const [filters, setFilters] = useState<Filters>(initialFilters);
  const [fires, setFires] = useState<FireDetection[]>([]);
  const [dailyStats, setDailyStats] = useState<DailyStat[]>([]);
  const [districtStats, setDistrictStats] = useState<DistrictStat[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ingesting, setIngesting] = useState(false);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [firesRes, daily, districts] = await Promise.all([
          fetchFires(filters, 2000, 0),
          fetchDailyStats(filters),
          fetchDistrictStats(filters, 10)
        ]);
        setFires(firesRes.items);
        setDailyStats(daily);
        setDistrictStats(districts);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Unknown error");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [filters]);

  const kpi = useMemo(() => {
    const totalFires = dailyStats.reduce((sum, d) => sum + d.fire_count, 0);
    const frpSum = dailyStats.reduce((sum, d) => sum + d.frp_sum, 0);
    const days = dailyStats.length || 1;
    const avg7 = totalFires / days;
    return {
      totalFires,
      frpSum,
      avg7
    };
  }, [dailyStats]);

  const handleExportGeoJSON = async () => {
    try {
      const blob = await downloadGeoJSON(filters);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "fires.geojson";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to export GeoJSON");
    }
  };

  const handleIngest = async () => {
    setIngesting(true);
    setError(null);
    try {
      const res = await ingestFromFirms(filters);
      // Trigger re-load by changing filters object identity
      setFilters(prev => ({ ...prev }));
      if (res.inserted === 0) {
        setError("Ingest completed but no new detections were inserted.");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to ingest from FIRMS");
    } finally {
      setIngesting(false);
    }
  };

  const handleFilterChange = (patch: Partial<Filters>) => {
    setFilters(prev => ({ ...prev, ...patch }));
  };

  return (
    <div className="app-root">
      <aside className="sidebar">
        <h2>VIIRS Active Fire Demo</h2>
        <p className="sidebar-subtitle">Punjab / Haryana – last 7 days by default</p>

        <div className="filter-group">
          <label>
            Start date
            <input
              type="date"
              value={filters.start}
              onChange={e => handleFilterChange({ start: e.target.value })}
            />
          </label>
          <label>
            End date
            <input
              type="date"
              value={filters.end}
              onChange={e => handleFilterChange({ end: e.target.value })}
            />
          </label>
        </div>

        <div className="filter-group">
          <label>
            State
            <select
              value={filters.state}
              onChange={e => handleFilterChange({ state: e.target.value as Filters["state"] })}
            >
              <option value="Both">Punjab + Haryana</option>
              <option value="Punjab">Punjab only</option>
              <option value="Haryana">Haryana only</option>
            </select>
          </label>
          <label>
            Min FRP
            <input
              type="number"
              min={0}
              value={filters.min_frp}
              onChange={e => handleFilterChange({ min_frp: Number(e.target.value) || 0 })}
            />
          </label>
        </div>

        <div className="filter-group">
          <label>
            Confidence
            <select
              value={filters.confidence}
              onChange={e => handleFilterChange({ confidence: e.target.value as any })}
            >
              <option value="">All</option>
              <option value="low">Low</option>
              <option value="nominal">Nominal</option>
              <option value="high">High</option>
            </select>
          </label>
          <label>
            Satellite
            <select
              value={filters.satellite}
              onChange={e =>
                handleFilterChange({ satellite: e.target.value as Filters["satellite"] })
              }
            >
              <option value="ALL">SNPP + NOAA-20</option>
              <option value="SNPP">SNPP only</option>
              <option value="NOAA20">NOAA-20 only</option>
            </select>
          </label>
        </div>

        <button className="button" onClick={handleExportGeoJSON}>
          Export current fires as GeoJSON
        </button>

        <button className="button secondary" onClick={handleIngest} disabled={ingesting}>
          {ingesting ? "Ingesting from FIRMS…" : "Ingest from FIRMS for date range"}
        </button>

        {loading && <p className="status">Loading...</p>}
        {error && <p className="status error">Error: {error}</p>}
      </aside>

      <main className="main">
        <section className="kpi-row">
          <div className="kpi-card">
            <div className="kpi-label">Active fires</div>
            <div className="kpi-value">{kpi.totalFires}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">FRP sum</div>
            <div className="kpi-value">{kpi.frpSum.toFixed(1)}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Avg fires / day</div>
            <div className="kpi-value">{kpi.avg7.toFixed(1)}</div>
          </div>
        </section>

        <section className="map-section">
          <MapContainer
            center={[30.5, 76.0]}
            zoom={7}
            style={{ width: "100%", height: "100%" }}
          >
            <TileLayer
              url={
                import.meta.env.VITE_MAPBOX_TOKEN
                  ? `https://api.mapbox.com/styles/v1/mapbox/light-v10/tiles/{z}/{x}/{y}?access_token=${
                      import.meta.env.VITE_MAPBOX_TOKEN
                    }`
                  : "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              }
              attribution='&copy; OpenStreetMap contributors'
            />
            {fires.map(fire => {
              const radius = Math.max(4, Math.min(18, fire.frp / 2));
              const opacity = Math.min(1, 0.3 + fire.frp / 50);
              return (
                <CircleMarker
                  key={fire.id}
                  center={[fire.lat, fire.lon]}
                  radius={radius}
                  pathOptions={{ color: "#e25822", fillColor: "#e25822", fillOpacity: opacity }}
                >
                  <Popup>
                    <div>
                      <div>
                        <strong>Date:</strong> {fire.acq_date} {fire.acq_time}
                      </div>
                      <div>
                        <strong>FRP:</strong> {fire.frp.toFixed(1)}
                      </div>
                      <div>
                        <strong>Confidence:</strong> {fire.confidence}
                      </div>
                      <div>
                        <strong>Satellite:</strong> {fire.satellite}
                      </div>
                      <div>
                        <strong>State:</strong> {fire.state || "N/A"}
                      </div>
                      <div>
                        <strong>District:</strong> {fire.district || "N/A"}
                      </div>
                    </div>
                  </Popup>
                </CircleMarker>
              );
            })}
          </MapContainer>
        </section>

        <section className="bottom-row">
          <div className="chart-card">
            <h3>Daily fire count</h3>
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={dailyStats}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Line type="monotone" dataKey="fire_count" stroke="#ff7300" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="chart-card">
            <h3>Daily FRP sum</h3>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={dailyStats}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="frp_sum" fill="#0088fe" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="table-card">
            <h3>Top 10 districts (FRP)</h3>
            <table>
              <thead>
                <tr>
                  <th>District</th>
                  <th>Fires</th>
                  <th>FRP sum</th>
                </tr>
              </thead>
              <tbody>
                {districtStats.map((d, idx) => (
                  <tr key={idx}>
                    <td>{d.district}</td>
                    <td>{d.fire_count}</td>
                    <td>{d.frp_sum.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  );
};

export default App;



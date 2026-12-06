import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CloudRain, Radar, RefreshCw } from "lucide-react";
import { api } from "../lib/api";
import {
  Card,
  ErrorBanner,
  LoadingSpinner,
  OriginBadge,
  RiskBadge,
  StatCard,
} from "../components/ui";
import type { AnomalyItem, EnvironmentalObservation, Region } from "../types/api";

export function EnvironmentalAnalyticsPage() {
  const [observations, setObservations] = useState<EnvironmentalObservation[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [regions, setRegions] = useState<Region[]>([]);
  const [selectedRegion, setSelectedRegion] = useState<number>(1);
  const [statusMsg, setStatusMsg] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([
      api.observations({ page_size: 40 }),
      api.envSummary(),
      api.anomalies({ page_size: 20 }),
      api.regions(),
    ])
      .then(([obs, sum, anom, regs]) => {
        setObservations(obs.items);
        setSummary(sum);
        setAnomalies(anom.items);
        setRegions(regs);
        if (regs.length > 0 && !selectedRegion) setSelectedRegion(regs[0].id);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const syncOpenMeteo = async () => {
    const reg = regions.find((r) => r.id === selectedRegion) || regions[0];
    if (!reg) return;
    setStatusMsg(`Fetching live Open-Meteo telemetry for ${reg.name}...`);
    try {
      const res = await api.syncOpenMeteo(reg.centroid_lat, reg.centroid_lon);
      setStatusMsg(
        res.status === "ok"
          ? `Live observation recorded for ${reg.name}: Temp ${res.data.temperature_c}°C, Rain ${res.data.rainfall_mm}mm.`
          : `Live API unavailable: ${res.error}`
      );
      load();
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const runAnomalyScan = async () => {
    setStatusMsg("Running Isolation Forest + Z-score anomaly scan...");
    try {
      const res = await api.scanAnomalies(2.5);
      setStatusMsg(
        `Scanned ${res.scanned_observations} observations; flagged ${res.anomalies_detected} new anomalies.`
      );
      load();
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorBanner message={error} />;

  const chartData = [...observations]
    .reverse()
    .slice(-25)
    .map((o) => ({
      time: new Date(o.observed_at).toLocaleDateString(),
      rainfall: o.rainfall_mm ?? 0,
      temp: o.temperature_c ?? 0,
      humidity: o.humidity_pct ?? 0,
    }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">Environmental Analytics & Anomaly Detection</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Meteorological ingestion telemetry, Open-Meteo live sync, and Isolation Forest + Z-score
            anomaly screening.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedRegion}
            onChange={(e) => setSelectedRegion(Number(e.target.value))}
            className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white"
          >
            {regions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
          <button
            onClick={syncOpenMeteo}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Fetch Open-Meteo Live
          </button>
          <button
            onClick={runAnomalyScan}
            className="inline-flex items-center gap-1.5 rounded-lg bg-violet-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-violet-500"
          >
            <Radar className="h-3.5 w-3.5" /> Scan Anomalies
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 text-xs text-cyan-200">
          {statusMsg}
        </div>
      )}

      {summary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard label="Observations" value={summary.observation_count} icon={<CloudRain className="h-5 w-5" />} />
          <StatCard label="Avg Rainfall" value={`${summary.avg_rainfall_mm ?? "-"} mm`} sublabel={`Max: ${summary.max_rainfall_mm ?? "-"} mm`} />
          <StatCard label="Avg Temperature" value={`${summary.avg_temperature_c ?? "-"} °C`} sublabel={`Humidity: ${summary.avg_humidity_pct ?? "-"}%`} />
          <StatCard label="Avg Soil Moisture / NDVI" value={`${summary.avg_soil_moisture ?? "-"} / ${summary.avg_ndvi ?? "-"}`} />
        </div>
      )}

      <Card>
        <h2 className="mb-3 text-sm font-bold">Observed Rainfall & Temperature Series</h2>
        <div className="h-[260px]">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
              <XAxis dataKey="time" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip />
              <Line type="monotone" dataKey="rainfall" stroke="#06b6d4" strokeWidth={2} name="Rainfall (mm)" />
              <Line type="monotone" dataKey="temp" stroke="#f97316" strokeWidth={2} name="Temp (°C)" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card>
        <h2 className="mb-3 text-sm font-bold">Detected Environmental Anomalies ({anomalies.length})</h2>
        <div className="space-y-2">
          {anomalies.map((a) => (
            <div
              key={a.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs"
            >
              <div>
                <div className="flex items-center gap-2">
                  <RiskBadge category={a.severity} />
                  <OriginBadge origin={a.data_origin} />
                  <span className="font-semibold">{a.metric_name}</span>
                  <span className="text-slate-400">({a.detector_type})</span>
                </div>
                <p className="mt-1 text-slate-300">{a.description}</p>
              </div>
              <div className="text-right text-[11px] text-slate-400">
                <p>Score: {a.anomaly_score}</p>
                <p>{new Date(a.detected_at).toLocaleString()}</p>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

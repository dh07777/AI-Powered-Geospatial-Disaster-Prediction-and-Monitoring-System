import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Play, Sparkles } from "lucide-react";
import { api } from "../lib/api";
import { Card, ErrorBanner, OriginBadge, RiskBadge } from "../components/ui";
import type { Prediction, Region } from "../types/api";

const HAZARD_DEFAULTS: Record<string, { title: string; subtitle: string; features: Record<string, number> }> = {
  flood: {
    title: "Flood Susceptibility & Risk Intelligence",
    subtitle: "Hydrological, terrain, soil saturation, and river proximity susceptibility model.",
    features: {
      rainfall_mm: 92,
      rainfall_7d_mm: 245,
      elevation_m: 38,
      slope_deg: 2.1,
      river_distance_m: 420,
      soil_moisture: 0.78,
      ndvi: 0.32,
      impervious_surface_pct: 55,
      drainage_density: 2.8,
    },
  },
  landslide: {
    title: "Landslide Susceptibility Intelligence",
    subtitle: "Slope gradient, antecedent 7-day rainfall, soil saturation, and lithology instability.",
    features: {
      slope_deg: 31,
      elevation_m: 1450,
      rainfall_7d_mm: 220,
      soil_moisture: 0.76,
      ndvi: 0.25,
      fault_distance_m: 1800,
      lithology_instability: 0.74,
      aspect_sin: 0.4,
    },
  },
  wildfire: {
    title: "Wildfire Risk Intelligence",
    subtitle: "Thermal stress, vapor pressure deficit, wind speed, fuel moisture, and dry-spell risk.",
    features: {
      temperature_c: 37,
      humidity_pct: 21,
      wind_speed_kmh: 44,
      ndvi: 0.48,
      rainfall_30d_mm: 6,
      slope_deg: 15,
      fuel_moisture_pct: 7.5,
      vpd_kpa: 4.8,
    },
  },
  drought: {
    title: "Drought Severity Intelligence",
    subtitle: "Multi-factor water deficit, soil moisture depletion, evapotranspiration, and SPI lag.",
    features: {
      rainfall_30d_mm: 12,
      temperature_c: 35,
      soil_moisture: 0.14,
      ndvi: 0.22,
      evapotranspiration_mm: 7.8,
      humidity_pct: 26,
      spi_lag1: -1.8,
    },
  },
  extreme_rainfall: {
    title: "Extreme Rainfall Risk Intelligence",
    subtitle: "Synoptic pressure drop, CAPE convective energy, and atmospheric moisture flux.",
    features: {
      pressure_hpa: 993,
      humidity_pct: 91,
      temperature_c: 29,
      wind_speed_kmh: 42,
      moisture_flux: 44,
      cape_j_kg: 2400,
      rainfall_24h_lag1: 68,
    },
  },
  cyclone: {
    title: "Cyclone Exposure Assessment",
    subtitle: "Sea surface temperature, central pressure, coastal proximity, and storm surge potential.",
    features: {
      sea_surface_temp_c: 29.8,
      pressure_hpa: 958,
      wind_speed_kmh: 165,
      coastal_distance_km: 12,
      elevation_m: 6,
      population_density: 4800,
      storm_surge_potential: 6.4,
    },
  },
};

export function HazardIntelligencePage({ initialHazard = "flood" }: { initialHazard?: string }) {
  const [hazard, setHazard] = useState(initialHazard);
  const [regions, setRegions] = useState<Region[]>([]);
  const [regionId, setRegionId] = useState<number | "">("");
  const [lat, setLat] = useState(26.1445);
  const [lon, setLon] = useState(91.7362);
  const [features, setFeatures] = useState<Record<string, number>>(
    HAZARD_DEFAULTS[initialHazard]?.features || HAZARD_DEFAULTS.flood.features
  );
  const [result, setResult] = useState<Prediction | null>(null);
  const [scenarios, setScenarios] = useState<Prediction[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setHazard(initialHazard);
    setFeatures(HAZARD_DEFAULTS[initialHazard]?.features || HAZARD_DEFAULTS.flood.features);
    setResult(null);
    setScenarios([]);
  }, [initialHazard]);

  useEffect(() => {
    api.regions().then((regs) => {
      setRegions(regs);
      if (regs.length > 0 && regionId === "") {
        setRegionId(regs[0].id);
        setLat(regs[0].centroid_lat);
        setLon(regs[0].centroid_lon);
      }
    });
  }, []);

  const onRegionChange = (idStr: string) => {
    if (!idStr) {
      setRegionId("");
      return;
    }
    const id = Number(idStr);
    setRegionId(id);
    const reg = regions.find((r) => r.id === id);
    if (reg) {
      setLat(reg.centroid_lat);
      setLon(reg.centroid_lon);
    }
  };

  const handlePredict = async () => {
    setRunning(true);
    setError("");
    try {
      const pred = await api.runPrediction({
        hazard_type: hazard,
        region_id: regionId || null,
        latitude: lat,
        longitude: lon,
        features,
        data_origin: "synthetic_simulation",
        scenario_name: "Interactive Command Center Assessment",
      });
      setResult(pred);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  };

  const handleScenarios = async () => {
    setRunning(true);
    setError("");
    const mildFeatures = Object.fromEntries(
      Object.entries(features).map(([k, v]) => [k, Number((v * 0.7).toFixed(2))])
    );
    const stressFeatures = Object.fromEntries(
      Object.entries(features).map(([k, v]) => [k, Number((v * 1.3).toFixed(2))])
    );
    try {
      const res = await api.runScenarios({
        hazard_type: hazard,
        region_id: regionId || null,
        latitude: lat,
        longitude: lon,
        scenarios: [
          { name: "Attenuated (-30%)", features: mildFeatures },
          { name: "Current Input", features },
          { name: "Amplified Stress (+30%)", features: stressFeatures },
        ],
      });
      setScenarios(res.scenarios);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  };

  const meta = HAZARD_DEFAULTS[hazard] || HAZARD_DEFAULTS.flood;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">{meta.title}</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">{meta.subtitle}</p>
        </div>
        <select
          value={hazard}
          onChange={(e) => {
            const h = e.target.value;
            setHazard(h);
            setFeatures(HAZARD_DEFAULTS[h].features);
            setResult(null);
            setScenarios([]);
          }}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
        >
          <option value="flood">Flood Risk</option>
          <option value="landslide">Landslide Susceptibility</option>
          <option value="wildfire">Wildfire Risk</option>
          <option value="drought">Drought Severity</option>
          <option value="extreme_rainfall">Extreme Rainfall</option>
          <option value="cyclone">Cyclone Exposure</option>
        </select>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="space-y-3 lg:col-span-2">
          <h2 className="text-sm font-bold">Environmental & Geospatial Inputs</h2>
          <div>
            <label className="text-[11px] text-slate-400">Reference Basin</label>
            <select
              value={regionId}
              onChange={(e) => onRegionChange(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
            >
              {regions.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} ({r.country})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-[11px] text-slate-400">Latitude</label>
              <input
                type="number"
                step="0.01"
                value={lat}
                onChange={(e) => setLat(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-white"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Longitude</label>
              <input
                type="number"
                step="0.01"
                value={lon}
                onChange={(e) => setLon(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            {Object.entries(features).map(([key, val]) => (
              <div key={key}>
                <label className="text-[11px] text-slate-400">{key}</label>
                <input
                  type="number"
                  step="any"
                  value={val}
                  onChange={(e) => setFeatures({ ...features, [key]: Number(e.target.value) })}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-white"
                />
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-2 pt-2">
            <button
              onClick={handlePredict}
              disabled={running}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-2 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" /> {running ? "Running..." : "Run Prediction + SHAP"}
            </button>
            <button
              onClick={handleScenarios}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-2 text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" /> Compare Scenarios
            </button>
          </div>
        </Card>

        <Card className="space-y-4 lg:col-span-3">
          {!result ? (
            <div className="py-16 text-center text-xs text-slate-400">
              Adjust parameters and click <strong>Run Prediction + SHAP</strong> to execute the
              calibrated ML pipeline.
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <p className="text-xs text-slate-400">Calibrated Risk Score</p>
                  <p className="text-3xl font-extrabold text-cyan-400">
                    {result.risk_score} / 100
                  </p>
                  <p className="text-xs text-slate-400">
                    Probability: {(result.probability * 100).toFixed(1)}% · Confidence:{" "}
                    {(result.confidence * 100).toFixed(1)}%
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1.5">
                  <RiskBadge category={result.risk_category} />
                  <OriginBadge origin={result.data_origin} />
                </div>
              </div>

              <div className="rounded-lg bg-slate-950/70 p-3 text-xs leading-relaxed text-slate-300">
                {result.explanation_text}
              </div>

              <div>
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">
                  Local SHAP Feature Contributions ({result.shap_explanation_json?.method})
                </h3>
                <div className="h-[230px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      layout="vertical"
                      data={result.shap_explanation_json?.contributions || []}
                      margin={{ left: 30, right: 20 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                      <XAxis type="number" tick={{ fontSize: 10 }} />
                      <YAxis dataKey="feature" type="category" width={120} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Bar dataKey="shap_value" radius={[0, 4, 4, 0]}>
                        {(result.shap_explanation_json?.contributions || []).map((c) => (
                          <Cell
                            key={c.feature}
                            fill={c.shap_value >= 0 ? "#f97316" : "#10b981"}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <p className="text-[11px] text-slate-400">
                <strong>Coverage:</strong> {result.coverage_note}
              </p>
            </>
          )}
        </Card>
      </div>

      {scenarios.length > 0 && (
        <Card>
          <h2 className="mb-3 text-sm font-bold">Scenario Sensitivity Comparison</h2>
          <div className="grid gap-3 md:grid-cols-3">
            {scenarios.map((sc) => (
              <div
                key={sc.id}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold">{sc.scenario_name}</span>
                  <RiskBadge category={sc.risk_category} />
                </div>
                <p className="mt-2 text-lg font-bold text-cyan-400">{sc.risk_score} / 100</p>
                <p className="text-slate-400">Prob: {(sc.probability * 100).toFixed(1)}%</p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

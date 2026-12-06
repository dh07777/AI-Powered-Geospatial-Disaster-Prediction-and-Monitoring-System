import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, AlertTriangle, Database, Globe2, Layers, ShieldAlert } from "lucide-react";
import { api } from "../lib/api";
import {
  Card,
  ErrorBanner,
  LoadingSpinner,
  RiskBadge,
  StatCard,
} from "../components/ui";
import { LeafletRiskMap } from "../components/LeafletRiskMap";
import type { DisasterEvent, Region } from "../types/api";

const TIER_COLORS: Record<string, string> = {
  low: "#10b981",
  moderate: "#f59e0b",
  high: "#f97316",
  critical: "#f43f5e",
};

export function ExecutiveOverviewPage() {
  const [overview, setOverview] = useState<any>(null);
  const [regions, setRegions] = useState<Region[]>([]);
  const [events, setEvents] = useState<DisasterEvent[]>([]);
  const [heatmap, setHeatmap] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api.overview(),
      api.regions(),
      api.disasters({ page_size: 80 }),
      api.geoHeatmap(),
    ])
      .then(([ov, regs, evs, hm]) => {
        setOverview(ov);
        setRegions(regs);
        setEvents(evs.items);
        setHeatmap(hm.points);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorBanner message={error} />;
  if (!overview) return null;

  const kpis = overview.kpis;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">Executive Overview</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Real-time SQLite telemetry across monitored basins, disaster observations, ML predictions,
          anomalies, and production models.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Monitored Regions"
          value={kpis.monitored_regions}
          sublabel="Verified basin polygons"
          icon={<Globe2 className="h-5 w-5" />}
        />
        <StatCard
          label="Predictions Executed"
          value={kpis.predictions_executed}
          sublabel={`${kpis.production_models} active production models`}
          icon={<Layers className="h-5 w-5" />}
        />
        <StatCard
          label="Active Risk Alerts"
          value={kpis.active_analytical_alerts}
          sublabel="Analytical risk notifications"
          icon={<AlertTriangle className="h-5 w-5" />}
        />
        <StatCard
          label="Unresolved Anomalies"
          value={kpis.unresolved_anomalies}
          sublabel={`${kpis.environmental_observations} env observations`}
          icon={<ShieldAlert className="h-5 w-5" />}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold">Global Risk & Disaster Map Snapshot</h2>
            <span className="text-xs text-slate-400">
              {regions.length} regions · {events.length} events · {heatmap.length} risk points
            </span>
          </div>
          <LeafletRiskMap
            regions={regions}
            events={events}
            heatmapPoints={heatmap}
            showClusters={false}
            heightClass="h-[340px]"
          />
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-bold">Predictions by Risk Category</h2>
          <div className="h-[240px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={overview.predictions_by_risk_tier}
                  dataKey="count"
                  nameKey="risk_category"
                  cx="50%"
                  cy="50%"
                  innerRadius={48}
                  outerRadius={82}
                  paddingAngle={3}
                >
                  {overview.predictions_by_risk_tier.map((entry: any) => (
                    <Cell
                      key={entry.risk_category}
                      fill={TIER_COLORS[entry.risk_category] || "#38bdf8"}
                    />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
            {overview.predictions_by_origin.map((o: any) => (
              <div key={o.data_origin} className="rounded-lg bg-slate-100 p-2 dark:bg-slate-800/60">
                <span className="block text-[10px] uppercase text-slate-400">{o.data_origin}</span>
                <span className="font-bold">{o.count} predictions</span>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-bold">Disaster Events by Hazard Type</h2>
          <div className="h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.events_by_hazard}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="hazard_type" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#06b6d4" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold">Top Regions by Assessed Risk Score</h2>
            <Activity className="h-4 w-4 text-cyan-500" />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-400 dark:border-slate-800">
                <tr>
                  <th className="py-2">Region</th>
                  <th className="py-2">Country</th>
                  <th className="py-2">Max Score</th>
                  <th className="py-2">Latest Tier</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {overview.region_risk_comparison.slice(0, 7).map((r: any) => (
                  <tr key={r.region_id}>
                    <td className="py-2 font-medium">{r.name}</td>
                    <td className="py-2 text-slate-400">{r.country}</td>
                    <td className="py-2 font-semibold">{r.max_risk_score}</td>
                    <td className="py-2">
                      <RiskBadge category={r.latest_risk_category} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      <Card className="text-xs text-slate-500 dark:text-slate-400">
        <Database className="mr-1.5 inline h-3.5 w-3.5 text-cyan-500" />
        Registered Datasets: <strong>{kpis.registered_datasets}</strong> · Historical & Live
        Disaster Events: <strong>{kpis.historical_and_live_events}</strong> · {overview.disclaimer}
      </Card>
    </div>
  );
}

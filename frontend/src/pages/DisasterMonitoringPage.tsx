import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "../lib/api";
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingSpinner,
  OriginBadge,
  RiskBadge,
} from "../components/ui";
import type { DisasterEvent } from "../types/api";

export function DisasterMonitoringPage() {
  const [events, setEvents] = useState<DisasterEvent[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [hazardFilter, setHazardFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [originFilter, setOriginFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [syncMsg, setSyncMsg] = useState("");
  const [error, setError] = useState("");

  const load = () => {
    setLoading(true);
    api
      .disasters({
        hazard_type: hazardFilter,
        severity: severityFilter,
        data_origin: originFilter,
        search,
        page,
        page_size: 15,
      })
      .then((res) => {
        setEvents(res.items);
        setTotal(res.total);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [page, hazardFilter, severityFilter, originFilter]);

  const handleUsgsSync = async () => {
    setSyncMsg("Querying live USGS GeoJSON earthquake feed...");
    try {
      const res = await api.syncUsgs(4.5);
      setSyncMsg(
        res.status === "ok"
          ? `USGS sync complete: ${res.events_added} new live events ingested.`
          : `USGS feed unavailable: ${res.error}`
      );
      load();
    } catch (e: any) {
      setSyncMsg(`USGS sync error: ${e.message}`);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">Disaster Monitoring</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Unified event ledger distinguishing historical records, simulated events, and live USGS
            observations ({total} records).
          </p>
        </div>
        <button
          onClick={handleUsgsSync}
          className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Sync Live USGS Feed
        </button>
      </div>

      {syncMsg && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 text-xs text-cyan-200">
          {syncMsg}
        </div>
      )}

      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <input
            placeholder="Search event title..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="rounded-lg border border-slate-300 bg-transparent px-3 py-1.5 text-xs dark:border-slate-700"
          />
          <select
            value={hazardFilter}
            onChange={(e) => {
              setPage(1);
              setHazardFilter(e.target.value);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Hazards</option>
            <option value="flood">Flood</option>
            <option value="landslide">Landslide</option>
            <option value="wildfire">Wildfire</option>
            <option value="drought">Drought</option>
            <option value="extreme_rainfall">Extreme Rainfall</option>
            <option value="cyclone">Cyclone</option>
            <option value="earthquake">Earthquake (USGS)</option>
          </select>
          <select
            value={severityFilter}
            onChange={(e) => {
              setPage(1);
              setSeverityFilter(e.target.value);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Severities</option>
            <option value="low">Low</option>
            <option value="moderate">Moderate</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
          <select
            value={originFilter}
            onChange={(e) => {
              setPage(1);
              setOriginFilter(e.target.value);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Data Origins</option>
            <option value="historical_analysis">Historical Analysis</option>
            <option value="live_observation">Live Observation</option>
            <option value="synthetic_simulation">Synthetic Simulation</option>
          </select>
          <button
            onClick={() => {
              setPage(1);
              load();
            }}
            className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
          >
            Apply Filters
          </button>
        </div>
      </Card>

      {error && <ErrorBanner message={error} />}
      {loading ? (
        <LoadingSpinner />
      ) : events.length === 0 ? (
        <EmptyState title="No disaster events found" description="Adjust filters or sync live feeds." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-400 dark:border-slate-800">
              <tr>
                <th className="py-2 pr-3">Event</th>
                <th className="py-2 pr-3">Hazard</th>
                <th className="py-2 pr-3">Severity</th>
                <th className="py-2 pr-3">Origin</th>
                <th className="py-2 pr-3">Coords</th>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2">Occurred At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {events.map((ev) => (
                <tr key={ev.id}>
                  <td className="py-2.5 pr-3 font-medium">{ev.title}</td>
                  <td className="py-2.5 pr-3 capitalize">{ev.hazard_type.replace("_", " ")}</td>
                  <td className="py-2.5 pr-3">
                    <RiskBadge category={ev.severity} />
                  </td>
                  <td className="py-2.5 pr-3">
                    <OriginBadge origin={ev.data_origin} />
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-[11px]">
                    {ev.latitude.toFixed(2)}, {ev.longitude.toFixed(2)}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-400">{ev.source_name}</td>
                  <td className="py-2.5 text-slate-400">
                    {new Date(ev.occurred_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
            <span>Page {page}</span>
            <div className="flex gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="rounded border border-slate-700 px-2.5 py-1 disabled:opacity-40"
              >
                Prev
              </button>
              <button
                disabled={events.length < 15}
                onClick={() => setPage((p) => p + 1)}
                className="rounded border border-slate-700 px-2.5 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner, OriginBadge, RiskBadge } from "../components/ui";
import type { Prediction } from "../types/api";

export function PredictionHistoryPage() {
  const [items, setItems] = useState<Prediction[]>([]);
  const [selected, setSelected] = useState<Prediction | null>(null);
  const [hazardFilter, setHazardFilter] = useState("");
  const [tierFilter, setTierFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    api
      .predictions({ hazard_type: hazardFilter, risk_category: tierFilter, page_size: 40 })
      .then((res) => {
        setItems(res.items);
        if (res.items.length > 0 && !selected) setSelected(res.items[0]);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [hazardFilter, tierFilter]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Prediction History</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Auditable ledger of calibrated hazard predictions, data origins, and stored explanations.
          </p>
        </div>
        <div className="flex gap-2">
          <select
            value={hazardFilter}
            onChange={(e) => setHazardFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
          >
            <option value="">All Hazards</option>
            <option value="flood">Flood</option>
            <option value="landslide">Landslide</option>
            <option value="wildfire">Wildfire</option>
            <option value="drought">Drought</option>
            <option value="extreme_rainfall">Extreme Rainfall</option>
            <option value="cyclone">Cyclone</option>
          </select>
          <select
            value={tierFilter}
            onChange={(e) => setTierFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
          >
            <option value="">All Risk Tiers</option>
            <option value="low">Low</option>
            <option value="moderate">Moderate</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="overflow-x-auto lg:col-span-2">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2">Hazard</th>
                  <th className="py-2">Score</th>
                  <th className="py-2">Tier</th>
                  <th className="py-2">Origin</th>
                  <th className="py-2">Confidence</th>
                  <th className="py-2">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {items.map((p) => (
                  <tr
                    key={p.id}
                    onClick={() => setSelected(p)}
                    className={`cursor-pointer hover:bg-slate-800/40 ${
                      selected?.id === p.id ? "bg-cyan-500/10" : ""
                    }`}
                  >
                    <td className="py-2 font-medium capitalize">{p.hazard_type.replace("_", " ")}</td>
                    <td className="py-2 font-bold">{p.risk_score}</td>
                    <td className="py-2">
                      <RiskBadge category={p.risk_category} />
                    </td>
                    <td className="py-2">
                      <OriginBadge origin={p.data_origin} />
                    </td>
                    <td className="py-2">{(p.confidence * 100).toFixed(0)}%</td>
                    <td className="py-2 text-slate-400">
                      {new Date(p.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card>
            <h2 className="mb-2 text-sm font-bold">Prediction Inspection</h2>
            {!selected ? (
              <p className="text-xs text-slate-400">Select a row to view full metadata.</p>
            ) : (
              <div className="space-y-2.5 text-xs">
                <div className="flex items-center justify-between">
                  <RiskBadge category={selected.risk_category} />
                  <OriginBadge origin={selected.data_origin} />
                </div>
                <p className="leading-relaxed text-slate-300">{selected.explanation_text}</p>
                <p className="text-slate-400">
                  <strong>Freshness:</strong> {selected.data_freshness}
                </p>
                <p className="text-slate-400">
                  <strong>Coverage:</strong> {selected.coverage_note}
                </p>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}

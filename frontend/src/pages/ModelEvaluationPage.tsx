import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner } from "../components/ui";

export function ModelEvaluationPage() {
  const [models, setModels] = useState<any[]>([]);
  const [hazardFilter, setHazardFilter] = useState("flood");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    api
      .compareModels(hazardFilter || undefined)
      .then((res) => {
        setModels(res.models);
        if (res.models.length > 0) setSelectedId(res.models[0].id);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [hazardFilter]);

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorBanner message={error} />;

  const chartData = models.map((m) => ({
    name: `${m.algorithm} (${m.version})`,
    roc_auc: m.metrics?.roc_auc ?? m.metrics?.accuracy ?? 0,
    pr_auc: m.metrics?.pr_auc ?? m.metrics?.macro_f1 ?? 0,
    f1: m.metrics?.f1 ?? m.metrics?.macro_f1 ?? 0,
  }));

  const active = models.find((m) => m.id === selectedId) || models[0];
  const calData =
    active?.calibration_data?.mean_predicted_value?.map((mp: number, i: number) => ({
      predicted: mp,
      observed: active.calibration_data.fraction_of_positives[i],
      ideal: mp,
    })) || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Model Evaluation & Calibration</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Held-out test split metrics, probability calibration curves, and confusion matrices.
          </p>
        </div>
        <select
          value={hazardFilter}
          onChange={(e) => setHazardFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
        >
          <option value="flood">Flood</option>
          <option value="landslide">Landslide</option>
          <option value="wildfire">Wildfire</option>
          <option value="drought">Drought</option>
          <option value="extreme_rainfall">Extreme Rainfall</option>
          <option value="cyclone">Cyclone</option>
          <option value="satellite_cnn">Satellite CNN</option>
        </select>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-bold">Algorithm Benchmark Comparison (Held-Out Test)</h2>
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="roc_auc" name="ROC-AUC / Acc" fill="#06b6d4" />
                <Bar dataKey="pr_auc" name="PR-AUC" fill="#8b5cf6" />
                <Bar dataKey="f1" name="F1 Score" fill="#10b981" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold">Reliability / Calibration Curve</h2>
            {models.length > 0 && (
              <select
                value={active?.id || ""}
                onChange={(e) => setSelectedId(Number(e.target.value))}
                className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-white"
              >
                {models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.algorithm} ({m.version})
                  </option>
                ))}
              </select>
            )}
          </div>
          {calData.length === 0 ? (
            <p className="py-16 text-center text-xs text-slate-400">
              Calibration curve not applicable for this model type.
            </p>
          ) : (
            <div className="h-[240px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={calData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis dataKey="predicted" tick={{ fontSize: 10 }} />
                  <YAxis domain={[0, 1]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="observed" stroke="#22d3ee" strokeWidth={2} name="Observed Freq" />
                  <Line type="monotone" dataKey="ideal" stroke="#64748b" strokeDasharray="4 4" name="Perfect Cal" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      {active?.confusion_matrix && (
        <Card>
          <h2 className="mb-2 text-sm font-bold">
            Confusion Matrix — {active.name} ({active.version})
          </h2>
          <div className="inline-grid grid-cols-2 gap-2 rounded-lg border border-slate-800 bg-slate-950 p-3 text-center text-xs">
            {active.confusion_matrix.flat().map((val: number, idx: number) => (
              <div key={idx} className="rounded bg-slate-900 px-6 py-3">
                <p className="text-[10px] text-slate-400">Cell {idx + 1}</p>
                <p className="text-lg font-bold text-cyan-400">{val}</p>
              </div>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-300">
            {Object.entries(active.metrics || {}).map(([k, v]) => (
              <span key={k} className="rounded bg-slate-800 px-2.5 py-1">
                {k}: <strong>{String(v)}</strong>
              </span>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

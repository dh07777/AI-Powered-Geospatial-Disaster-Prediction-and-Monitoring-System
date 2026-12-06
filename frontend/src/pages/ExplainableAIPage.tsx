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
import { Brain } from "lucide-react";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner, OriginBadge, RiskBadge } from "../components/ui";
import type { Prediction } from "../types/api";

export function ExplainableAIPage() {
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .predictions({ page_size: 30 })
      .then((res) => {
        setPredictions(res.items);
        if (res.items.length > 0) setSelectedId(res.items[0].id);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorBanner message={error} />;

  const active = predictions.find((p) => p.id === selectedId) || predictions[0];
  const contribs = active?.shap_explanation_json?.contributions || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-bold">
            <Brain className="h-5 w-5 text-cyan-400" /> Explainable AI (SHAP Attribution Explorer)
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Local prediction feature contributions, confidence intervals, and non-causal statistical
            interpretation.
          </p>
        </div>
        {predictions.length > 0 && (
          <select
            value={active?.id || ""}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
          >
            {predictions.map((p) => (
              <option key={p.id} value={p.id}>
                #{p.id} — {p.hazard_type} ({p.risk_score}/100)
              </option>
            ))}
          </select>
        )}
      </div>

      {active && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="space-y-3 lg:col-span-2">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold">
                SHAP Local Attribution ({active.shap_explanation_json?.method})
              </h2>
              <span className="text-xs text-slate-400">
                Base Value: {active.shap_explanation_json?.base_value}
              </span>
            </div>
            <div className="h-[320px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart layout="vertical" data={contribs} margin={{ left: 30, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="feature" type="category" width={135} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="shap_value" radius={[0, 4, 4, 0]}>
                    {contribs.map((c) => (
                      <Cell key={c.feature} fill={c.shap_value >= 0 ? "#f43f5e" : "#10b981"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="space-y-3">
            <div className="flex items-center justify-between">
              <RiskBadge category={active.risk_category} />
              <OriginBadge origin={active.data_origin} />
            </div>
            <h3 className="text-sm font-bold">Human-Readable Narrative</h3>
            <p className="rounded-lg bg-slate-950/70 p-3 text-xs leading-relaxed text-slate-300">
              {active.explanation_text}
            </p>
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-[11px] text-amber-200">
              {active.shap_explanation_json?.disclaimer ||
                "SHAP values show statistical association with the model prediction, never physical causation."}
            </div>
            <p className="text-[11px] text-slate-400">
              <strong>Limitations:</strong> {active.limitations}
            </p>
          </Card>
        </div>
      )}
    </div>
  );
}

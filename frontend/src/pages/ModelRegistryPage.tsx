import { useEffect, useState } from "react";
import { CheckCircle, Layers } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner } from "../components/ui";
import type { ModelVersionItem } from "../types/api";

export function ModelRegistryPage() {
  const { isAdmin } = useAuth();
  const [models, setModels] = useState<ModelVersionItem[]>([]);
  const [msg, setMsg] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = () => {
    setLoading(true);
    api
      .models()
      .then(setModels)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const promote = async (id: number) => {
    setError("");
    setMsg("");
    try {
      const updated = await api.promoteModel(id);
      setMsg(`Promoted ${updated.name} (${updated.version}) to production.`);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-bold">
          <Layers className="h-5 w-5 text-cyan-400" /> Model Registry & Promotion Governance
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Only validated models passing leakage checks can be manually promoted to production by an
          Admin.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {msg && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
          {msg}
        </div>
      )}

      <Card className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="py-2">Model</th>
              <th className="py-2">Hazard</th>
              <th className="py-2">Version</th>
              <th className="py-2">Status</th>
              <th className="py-2">Key Metrics</th>
              <th className="py-2">Dataset</th>
              <th className="py-2">Governance Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {models.map((m) => (
              <tr key={m.id}>
                <td className="py-2.5 font-semibold">{m.name}</td>
                <td className="py-2.5 capitalize">{m.hazard_type.replace("_", " ")}</td>
                <td className="py-2.5 font-mono">{m.version}</td>
                <td className="py-2.5">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      m.status === "production"
                        ? "bg-emerald-500/20 text-emerald-300"
                        : m.status === "validated"
                        ? "bg-cyan-500/20 text-cyan-300"
                        : "bg-slate-700 text-slate-300"
                    }`}
                  >
                    {m.status}
                  </span>
                </td>
                <td className="py-2.5 font-mono text-[11px]">
                  {m.metrics_json.roc_auc !== undefined
                    ? `ROC-AUC ${m.metrics_json.roc_auc} | F1 ${m.metrics_json.f1}`
                    : m.metrics_json.mae !== undefined
                    ? `MAE ${m.metrics_json.mae} | RMSE ${m.metrics_json.rmse}`
                    : `Acc ${m.metrics_json.accuracy} | F1 ${m.metrics_json.macro_f1}`}
                </td>
                <td className="py-2.5 text-slate-400">{m.dataset_version}</td>
                <td className="py-2.5">
                  {m.status === "production" ? (
                    <span className="inline-flex items-center gap-1 text-emerald-400">
                      <CheckCircle className="h-3.5 w-3.5" /> Active
                    </span>
                  ) : (
                    <button
                      disabled={!isAdmin || m.status !== "validated"}
                      onClick={() => promote(m.id)}
                      className="rounded border border-cyan-500/40 px-2.5 py-1 text-[11px] font-semibold text-cyan-300 hover:bg-cyan-500/10 disabled:opacity-40"
                      title={isAdmin ? "" : "Admin role required to promote models"}
                    >
                      Promote
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

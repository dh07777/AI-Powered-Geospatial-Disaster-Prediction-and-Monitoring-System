import { useEffect, useState } from "react";
import { Cpu, Play } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner } from "../components/ui";

export function ModelTrainingPage() {
  const { canOperate } = useAuth();
  const [hazardType, setHazardType] = useState("flood");
  const [algorithm, setAlgorithm] = useState("xgboost");
  const [runs, setRuns] = useState<any[]>([]);
  const [training, setTraining] = useState(false);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const loadRuns = () => {
    api
      .trainingRuns()
      .then(setRuns)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadRuns();
  }, []);

  const handleTrain = async () => {
    setTraining(true);
    setError("");
    setMsg("");
    try {
      const res = await api.trainModel({
        hazard_type: hazardType,
        algorithm,
        test_size: 0.2,
        val_size: 0.15,
      });
      setMsg(
        `Trained ${res.model.name} (${res.model.version}) — status: ${res.model.status}. ${res.message}`
      );
      loadRuns();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setTraining(false);
    }
  };

  const validAlgos =
    hazardType === "satellite_cnn"
      ? ["cnn"]
      : hazardType === "drought" || hazardType === "extreme_rainfall"
      ? ["lightgbm", "xgboost", "random_forest", "lstm", "gru"]
      : ["xgboost", "lightgbm", "random_forest"];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold">Model Training Console</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Reproducible train/validation/test splits with leakage verification and non-automatic
          promotion governance.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {msg && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
          {msg}
        </div>
      )}

      <Card>
        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="text-xs text-slate-400">Hazard Pipeline</label>
            <select
              value={hazardType}
              onChange={(e) => {
                const h = e.target.value;
                setHazardType(h);
                if (h === "satellite_cnn") setAlgorithm("cnn");
                else if (algorithm === "cnn") setAlgorithm("xgboost");
              }}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            >
              <option value="flood">Flood Susceptibility</option>
              <option value="landslide">Landslide Susceptibility</option>
              <option value="wildfire">Wildfire Risk</option>
              <option value="drought">Drought Severity</option>
              <option value="extreme_rainfall">Extreme Rainfall</option>
              <option value="cyclone">Cyclone Exposure</option>
              <option value="satellite_cnn">Satellite Patch CNN</option>
            </select>
          </div>

          <div>
            <label className="text-xs text-slate-400">Architecture</label>
            <select
              value={algorithm}
              onChange={(e) => setAlgorithm(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            >
              {validAlgos.map((a) => (
                <option key={a} value={a}>
                  {a.toUpperCase()}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-end">
            <button
              onClick={handleTrain}
              disabled={!canOperate || training}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-40"
              title={canOperate ? "" : "Sign in as Analyst or Admin to train models"}
            >
              <Play className="h-3.5 w-3.5" />{" "}
              {training ? "Training & Calibrating..." : "Execute Training Run"}
            </button>
          </div>
        </div>
      </Card>

      {loading ? (
        <LoadingSpinner />
      ) : (
        <Card className="overflow-x-auto">
          <h2 className="mb-3 flex items-center gap-1.5 text-sm font-bold">
            <Cpu className="h-4 w-4 text-cyan-500" /> Training Run Audit History ({runs.length})
          </h2>
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Hazard</th>
                <th className="py-2">Algorithm</th>
                <th className="py-2">Split Strategy</th>
                <th className="py-2">Train / Val / Test</th>
                <th className="py-2">Leakage Check</th>
                <th className="py-2">Duration</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {runs.map((r) => (
                <tr key={r.id}>
                  <td className="py-2 font-medium">{r.hazard_type}</td>
                  <td className="py-2 uppercase">{r.algorithm}</td>
                  <td className="py-2 text-slate-400">{r.split_strategy}</td>
                  <td className="py-2">
                    {r.train_size} / {r.val_size} / {r.test_size}
                  </td>
                  <td className="py-2 text-emerald-400">
                    {r.leakage_checks_passed ? "PASSED" : "FAILED"}
                  </td>
                  <td className="py-2">{r.duration_seconds}s</td>
                  <td className="py-2 uppercase text-cyan-400">{r.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

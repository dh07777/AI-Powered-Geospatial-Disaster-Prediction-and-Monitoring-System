import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Satellite, Upload } from "lucide-react";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner } from "../components/ui";

export function SatelliteAnalysisPage() {
  const [samples, setSamples] = useState<any[]>([]);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .satelliteSamples()
      .then((res) => setSamples(res.tiles || []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const classifySample = async (samplePath: string) => {
    setRunning(true);
    setError("");
    try {
      const res = await api.classifySatellite(undefined, samplePath);
      setResult(res);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setRunning(true);
    setError("");
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.classifySatellite(fd);
      setResult(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingSpinner />;

  const probData = result?.class_probabilities
    ? Object.entries(result.class_probabilities).map(([name, prob]) => ({
        name,
        probability: Number(((prob as number) * 100).toFixed(1)),
      }))
    : [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold">Satellite Image Analysis (PyTorch CNN)</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Patch-level optical terrain classification trained exclusively on labeled satellite tiles
          (flooded basin, burn scar, landslide scarp, healthy terrain).
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="flex items-center gap-1.5 text-sm font-bold">
            <Upload className="h-4 w-4 text-cyan-500" /> Upload Satellite Patch or Test Labeled Tile
          </h2>
          <input
            type="file"
            accept=".png,.jpg,.jpeg,.tif,.tiff"
            onChange={handleFileUpload}
            className="block w-full text-xs text-slate-400 file:mr-3 file:rounded-lg file:border-0 file:bg-cyan-600 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white"
          />

          <div className="pt-2">
            <p className="mb-2 text-xs font-semibold text-slate-400">
              Labeled Benchmark Patches ({samples.length} available)
            </p>
            <div className="grid max-h-64 gap-2 overflow-y-auto sm:grid-cols-2">
              {samples.map((tile, idx) => (
                <button
                  key={idx}
                  disabled={running}
                  onClick={() => classifySample(tile.file_path)}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-left text-xs hover:border-cyan-500/60"
                >
                  <div>
                    <p className="font-semibold capitalize">{tile.label.replace("_", " ")}</p>
                    <p className="text-[10px] text-slate-400">{tile.data_origin}</p>
                  </div>
                  <Satellite className="h-4 w-4 text-cyan-400" />
                </button>
              ))}
            </div>
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-bold">CNN Classification Result</h2>
          {!result ? (
            <p className="py-12 text-center text-xs text-slate-400">
              Select a labeled benchmark patch or upload a PNG/GeoTIFF patch to run PyTorch CNN
              inference.
            </p>
          ) : (
            <div className="space-y-4">
              <div className="rounded-lg bg-slate-950/70 p-3">
                <p className="text-xs text-slate-400">Predicted Class ({result.image_name})</p>
                <p className="text-xl font-bold capitalize text-cyan-400">
                  {result.predicted_class.replace("_", " ")}
                </p>
                <p className="text-xs text-slate-300">
                  Confidence: {(result.confidence * 100).toFixed(1)}% · Model {result.model_version}
                </p>
              </div>
              <div className="h-[200px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={probData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} unit="%" />
                    <Tooltip />
                    <Bar dataKey="probability" fill="#22d3ee" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <p className="text-[11px] text-amber-300">{result.disclaimer}</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

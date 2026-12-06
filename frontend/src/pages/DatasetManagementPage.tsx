import React, { useEffect, useState } from "react";
import { Database, Upload } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner, OriginBadge } from "../components/ui";
import type { DatasetItem } from "../types/api";

export function DatasetManagementPage() {
  const { canOperate } = useAuth();
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [origin, setOrigin] = useState("historical_analysis");
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([api.datasets(), api.ingestionJobs()])
      .then(([ds, jb]) => {
        setDatasets(ds);
        setJobs(jb);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !name) return;
    setError("");
    setMsg("Uploading and validating dataset...");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("dataset_name", name);
    fd.append("data_origin", origin);
    try {
      const res = await api.uploadDataset(fd);
      setMsg(
        `Ingested ${res.dataset.name} (${res.ingestion_job.records_ingested} records, status: ${res.ingestion_job.status}).`
      );
      setName("");
      setFile(null);
      load();
    } catch (err: any) {
      setError(err.message);
      setMsg("");
    }
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold">Dataset Management & Provenance Logs</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Upload validated CSV, GeoJSON, or GeoTIFF files with SHA-256 checksums and schema audits.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {msg && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 text-xs text-cyan-200">
          {msg}
        </div>
      )}

      <Card>
        <h2 className="mb-3 flex items-center gap-1.5 text-sm font-bold">
          <Upload className="h-4 w-4 text-cyan-500" /> Ingest New Dataset (CSV / GeoJSON / GeoTIFF)
        </h2>
        <form onSubmit={handleUpload} className="grid gap-3 sm:grid-cols-4">
          <input
            placeholder="Dataset Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
          />
          <select
            value={origin}
            onChange={(e) => setOrigin(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
          >
            <option value="historical_analysis">Historical Analysis</option>
            <option value="synthetic_simulation">Synthetic Simulation</option>
            <option value="live_observation">Live Observation</option>
          </select>
          <input
            type="file"
            accept=".csv,.geojson,.json,.tif,.tiff"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            required
            className="text-xs text-slate-400"
          />
          <button
            type="submit"
            disabled={!canOperate}
            className="rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-40"
            title={canOperate ? "" : "Sign in as Analyst or Admin"}
          >
            Upload & Validate
          </button>
        </form>
      </Card>

      <Card className="overflow-x-auto">
        <h2 className="mb-3 flex items-center gap-1.5 text-sm font-bold">
          <Database className="h-4 w-4 text-cyan-500" /> Registered Datasets ({datasets.length})
        </h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="py-2">Name</th>
              <th className="py-2">Format</th>
              <th className="py-2">Origin</th>
              <th className="py-2">Rows</th>
              <th className="py-2">SHA-256 (prefix)</th>
              <th className="py-2">License</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {datasets.map((d) => (
              <tr key={d.id}>
                <td className="py-2 font-medium">{d.name}</td>
                <td className="py-2 uppercase">{d.format}</td>
                <td className="py-2">
                  <OriginBadge origin={d.data_origin} />
                </td>
                <td className="py-2">{d.row_count.toLocaleString()}</td>
                <td className="py-2 font-mono text-[11px] text-slate-400">
                  {d.checksum_sha256.slice(0, 14)}...
                </td>
                <td className="py-2 text-slate-400">{d.license}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <Card className="overflow-x-auto">
        <h2 className="mb-3 text-sm font-bold">Recent Ingestion Jobs ({jobs.length})</h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="py-2">Source</th>
              <th className="py-2">Status</th>
              <th className="py-2">Ingested</th>
              <th className="py-2">Rejected</th>
              <th className="py-2">Triggered By</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {jobs.slice(0, 15).map((j) => (
              <tr key={j.id}>
                <td className="py-2 font-medium">{j.source_name}</td>
                <td className="py-2 uppercase text-cyan-400">{j.status}</td>
                <td className="py-2">{j.records_ingested}</td>
                <td className="py-2">{j.records_rejected}</td>
                <td className="py-2 text-slate-400">{j.triggered_by}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

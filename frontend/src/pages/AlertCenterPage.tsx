import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner, RiskBadge } from "../components/ui";
import type { AlertItem } from "../types/api";

export function AlertCenterPage() {
  const { canOperate } = useAuth();
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [meta, setMeta] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([api.alerts({ status: statusFilter, page_size: 40 }), api.alertMeta()])
      .then(([res, m]) => {
        setAlerts(res.items);
        setMeta(m);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  const handleAck = async (id: number) => {
    try {
      await api.acknowledgeAlert(id);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleResolve = async (id: number) => {
    try {
      await api.resolveAlert(id, "Reviewed and resolved via Command Center.");
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Alert Center</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Analytical Risk Notifications with configurable thresholds, acknowledgment, and
            resolution workflows.
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      {meta && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
          <span>
            <strong>{meta.notice_classification}:</strong> {meta.disclaimer} (Active:{" "}
            {meta.counts.active} · Acknowledged: {meta.counts.acknowledged} · Resolved:{" "}
            {meta.counts.resolved})
          </span>
        </div>
      )}

      {error && <ErrorBanner message={error} />}
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="space-y-2.5">
          {alerts.map((a) => (
            <Card key={a.id} className="flex flex-wrap items-center justify-between gap-3">
              <div className="max-w-3xl space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-400" />
                  <span className="text-sm font-bold">{a.title}</span>
                  <RiskBadge category={a.severity} />
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] uppercase text-slate-300">
                    {a.status}
                  </span>
                </div>
                <p className="text-xs text-slate-300">{a.message}</p>
                <p className="text-[11px] text-slate-400">
                  Threshold: {a.threshold_used} · Metric: {a.metric_value} · Created:{" "}
                  {new Date(a.created_at).toLocaleString()}
                </p>
              </div>
              <div className="flex gap-2">
                {a.status === "active" && (
                  <button
                    disabled={!canOperate}
                    onClick={() => handleAck(a.id)}
                    className="rounded-lg border border-amber-500/40 px-3 py-1.5 text-xs font-semibold text-amber-300 hover:bg-amber-500/10 disabled:opacity-40"
                    title={canOperate ? "" : "Sign in as Analyst or Admin"}
                  >
                    Acknowledge
                  </button>
                )}
                {a.status !== "resolved" && (
                  <button
                    disabled={!canOperate}
                    onClick={() => handleResolve(a.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
                    title={canOperate ? "" : "Sign in as Analyst or Admin"}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Resolve
                  </button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

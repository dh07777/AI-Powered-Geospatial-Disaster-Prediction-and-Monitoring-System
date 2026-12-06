import { useEffect, useState } from "react";
import { Save, Settings, Shield } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner } from "../components/ui";

export function SystemSettingsPage() {
  const { isAdmin } = useAuth();
  const [settings, setSettings] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .settings()
      .then((rows) => {
        setSettings(rows);
        const map: Record<string, string> = {};
        rows.forEach((r) => {
          map[r.key] = JSON.stringify(r.value_json, null, 2);
        });
        setDrafts(map);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));

    if (isAdmin) {
      api.auditLogs().then(setAuditLogs).catch(() => {});
    }
  };

  useEffect(() => {
    load();
  }, [isAdmin]);

  const saveKey = async (key: string) => {
    setError("");
    setMsg("");
    try {
      const parsed = JSON.parse(drafts[key]);
      await api.updateSetting(key, parsed);
      setMsg(`Updated setting '${key}'.`);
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
          <Settings className="h-5 w-5 text-cyan-400" /> System Settings & Security Audit
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Configure risk tier thresholds, alert notification rules, and public data feed settings.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {msg && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
          {msg}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        {settings.map((s) => (
          <Card key={s.key} className="space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold">{s.key}</h2>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] uppercase text-slate-300">
                {s.category}
              </span>
            </div>
            <p className="text-xs text-slate-400">{s.description}</p>
            <textarea
              rows={7}
              value={drafts[s.key] || ""}
              onChange={(e) => setDrafts({ ...drafts, [s.key]: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2 font-mono text-[11px] text-cyan-200"
            />
            <button
              disabled={!isAdmin}
              onClick={() => saveKey(s.key)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-40"
              title={isAdmin ? "" : "Admin role required to save settings"}
            >
              <Save className="h-3.5 w-3.5" /> Save Configuration
            </button>
          </Card>
        ))}
      </div>

      {isAdmin && (
        <Card className="overflow-x-auto">
          <h2 className="mb-3 flex items-center gap-1.5 text-sm font-bold">
            <Shield className="h-4 w-4 text-cyan-500" /> Admin Security Audit Trail
          </h2>
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Action</th>
                <th className="py-2">User</th>
                <th className="py-2">Resource</th>
                <th className="py-2">Request ID</th>
                <th className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {auditLogs.slice(0, 20).map((l) => (
                <tr key={l.id}>
                  <td className="py-2 font-medium">{l.action}</td>
                  <td className="py-2">{l.username}</td>
                  <td className="py-2 text-slate-400">
                    {l.resource_type}:{l.resource_id}
                  </td>
                  <td className="py-2 font-mono text-[10px] text-slate-400">{l.request_id}</td>
                  <td className="py-2 text-slate-400">
                    {new Date(l.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

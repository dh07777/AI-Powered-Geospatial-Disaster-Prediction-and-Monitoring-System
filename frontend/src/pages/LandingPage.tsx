import { useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Brain,
  Database,
  Globe2,
  Layers,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { Card } from "../components/ui";

export function LandingPage() {
  const navigate = useNavigate();

  const capabilities = [
    {
      icon: Globe2,
      title: "Geospatial Intelligence",
      desc: "GeoPandas spatial joins, PyProj geodesic proximity, DBSCAN event clustering, GeoTIFF terrain inspection, and interactive Leaflet layers.",
    },
    {
      icon: Activity,
      title: "6-Hazard Prediction Engine",
      desc: "Calibrated Random Forest, XGBoost, LightGBM, PyTorch LSTM/GRU temporal forecasters, and PyTorch Satellite CNN classifiers.",
    },
    {
      icon: Brain,
      title: "SHAP Explainable AI",
      desc: "Local feature attributions, calibrated confidence bounds, explicit data-origin tagging, and statistical-association disclaimers.",
    },
    {
      icon: ShieldAlert,
      title: "Anomaly & Alert Workflows",
      desc: "Isolation Forest + Z-score/IQR environmental anomaly detection feeding acknowledge/resolve analytical alert pipelines.",
    },
    {
      icon: Database,
      title: "Provenance-Tracked Ingestion",
      desc: "Validates CSV, GeoJSON, GeoTIFF, Open-Meteo, and USGS feeds with SHA-256 checksums without fabricating missing values.",
    },
    {
      icon: Layers,
      title: "Leakage-Free Model Governance",
      desc: "Strict train/val/test separation, calibration curves, confusion matrices, and gated manual production promotion.",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-gradient-to-br from-slate-900 via-slate-900 to-cyan-950/60 p-8 text-white shadow-lg">
        <div className="max-w-3xl space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-300">
            <ShieldCheck className="h-4 w-4" />
            Open-Source Geospatial Risk & ML Governance Platform
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">
            GeoSentinel AI — Geospatial Disaster Prediction & Risk Command Center
          </h1>
          <p className="text-sm leading-relaxed text-slate-300 sm:text-base">
            A production-oriented analytical platform combining calibrated multi-hazard machine
            learning, PyTorch temporal & vision models, SHAP explainability, Isolation Forest
            anomaly detection, and interactive geospatial intelligence — running locally on FastAPI,
            SQLite, and React with zero paid API dependencies.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <button
              onClick={() => navigate("/")}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
            >
              Open Executive Overview <ArrowRight className="h-4 w-4" />
            </button>
            <button
              onClick={() => navigate("/geospatial")}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800/80 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Launch Geospatial Explorer
            </button>
            <button
              onClick={() => navigate("/evaluation")}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800/80 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Inspect Model Evaluation
            </button>
          </div>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {capabilities.map((cap) => {
          const Icon = cap.icon;
          return (
            <Card key={cap.title}>
              <div className="flex items-start gap-3">
                <div className="rounded-lg bg-cyan-500/10 p-2.5 text-cyan-500">
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold">{cap.title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
                    {cap.desc}
                  </p>
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

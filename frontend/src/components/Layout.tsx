import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Brain,
  CloudRain,
  Compass,
  Cpu,
  Database,
  Flame,
  Globe2,
  History,
  Layers,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Moon,
  Mountain,
  Satellite,
  Settings,
  ShieldCheck,
  Sun,
  SunMedium,
  Waves,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { DisclaimerBanner } from "./ui";

const NAV_GROUPS = [
  {
    title: "Command Center",
    items: [
      { to: "/", label: "Executive Overview", icon: LayoutDashboard },
      { to: "/monitoring", label: "Disaster Monitoring", icon: Activity },
      { to: "/geospatial", label: "Geospatial Explorer", icon: Globe2 },
      { to: "/landing", label: "Platform Overview", icon: Compass },
    ],
  },
  {
    title: "Hazard Intelligence",
    items: [
      { to: "/hazards/flood", label: "Flood Intelligence", icon: Waves },
      { to: "/hazards/landslide", label: "Landslide Intelligence", icon: Mountain },
      { to: "/hazards/wildfire", label: "Wildfire Intelligence", icon: Flame },
      { to: "/hazards/drought", label: "Drought Intelligence", icon: SunMedium },
      { to: "/satellite", label: "Satellite Image Analysis", icon: Satellite },
    ],
  },
  {
    title: "Analytics & AI Trust",
    items: [
      { to: "/environment", label: "Environmental Analytics", icon: CloudRain },
      { to: "/predictions", label: "Prediction History", icon: History },
      { to: "/explainability", label: "Explainable AI (SHAP)", icon: Brain },
      { to: "/alerts", label: "Alert Center", icon: AlertTriangle },
    ],
  },
  {
    title: "MLOps & Governance",
    items: [
      { to: "/datasets", label: "Dataset Management", icon: Database },
      { to: "/training", label: "Model Training", icon: Cpu },
      { to: "/models", label: "Model Registry", icon: Layers },
      { to: "/evaluation", label: "Model Evaluation", icon: BarChart3 },
      { to: "/settings", label: "System Settings", icon: Settings },
    ],
  },
];

export function Layout() {
  const { user, login, logout } = useAuth();
  const navigate = useNavigate();
  const [dark, setDark] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("Admin@Geo2026!");
  const [loginErr, setLoginErr] = useState("");
  const [healthStatus, setHealthStatus] = useState<string>("checking");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    api
      .health()
      .then((h) => setHealthStatus(h.status || "healthy"))
      .catch(() => setHealthStatus("offline"));
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginErr("");
    try {
      await login(username, password);
      setLoginOpen(false);
    } catch (err: any) {
      setLoginErr(err.message || "Authentication failed");
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform border-r border-slate-200 bg-white transition-transform dark:border-slate-800 dark:bg-slate-900 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-slate-200 px-4 dark:border-slate-800">
          <button
            onClick={() => navigate("/")}
            className="flex items-center gap-2 text-left font-bold tracking-tight"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-500">
              <ShieldCheck className="h-5 w-5" />
            </span>
            <div>
              <span className="text-sm font-bold">GeoSentinel AI</span>
              <span className="block text-[10px] font-normal text-slate-500 dark:text-slate-400">
                Geospatial Risk Platform
              </span>
            </div>
          </button>
          <button className="lg:hidden" onClick={() => setMobileOpen(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="h-[calc(100vh-3.5rem)] overflow-y-auto p-3 space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <p className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                {group.title}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      onClick={() => setMobileOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors ${
                          isActive
                            ? "bg-cyan-500/15 text-cyan-600 dark:text-cyan-300"
                            : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800/70"
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
          <div className="flex items-center gap-3">
            <button
              className="rounded-lg p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800 lg:hidden"
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                healthStatus === "healthy"
                  ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
                  : "bg-rose-500/15 text-rose-500"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  healthStatus === "healthy" ? "bg-emerald-500" : "bg-rose-500"
                }`}
              />
              Backend: {healthStatus}
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setDark((d) => !d)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              title="Toggle theme"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {user ? (
              <div className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-1.5 text-xs dark:border-slate-700">
                <span className="font-semibold">{user.username}</span>
                <span className="rounded bg-cyan-500/15 px-1.5 py-0.5 text-[10px] uppercase text-cyan-400">
                  {user.role}
                </span>
                <button
                  onClick={logout}
                  className="ml-1 text-slate-400 hover:text-rose-400"
                  title="Sign out"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => setLoginOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500"
              >
                <Lock className="h-3.5 w-3.5" /> Sign In
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 space-y-4 p-4 md:p-6">
          <DisclaimerBanner />
          <Outlet />
        </main>
      </div>

      {/* Login Modal */}
      {loginOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-white">Operator Authentication</h2>
              <button onClick={() => setLoginOpen(false)} className="text-slate-400 hover:text-white">
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Sign in for training, dataset upload, alert resolution, and model promotion.
            </p>
            <form onSubmit={handleLogin} className="mt-4 space-y-3">
              <div>
                <label className="text-xs text-slate-300">Username</label>
                <input
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="text-xs text-slate-300">Password</label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              {loginErr && <p className="text-xs text-rose-400">{loginErr}</p>}
              <div className="flex gap-2 text-[11px] text-slate-400">
                <button
                  type="button"
                  onClick={() => {
                    setUsername("admin");
                    setPassword("Admin@Geo2026!");
                  }}
                  className="rounded border border-slate-700 px-2 py-1 hover:bg-slate-800"
                >
                  Demo Admin
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setUsername("analyst");
                    setPassword("Analyst@Geo2026!");
                  }}
                  className="rounded border border-slate-700 px-2 py-1 hover:bg-slate-800"
                >
                  Demo Analyst
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setUsername("viewer");
                    setPassword("Viewer@Geo2026!");
                  }}
                  className="rounded border border-slate-700 px-2 py-1 hover:bg-slate-800"
                >
                  Demo Viewer
                </button>
              </div>
              <button
                type="submit"
                className="w-full rounded-lg bg-cyan-600 py-2 text-sm font-semibold text-white hover:bg-cyan-500"
              >
                Authenticate
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

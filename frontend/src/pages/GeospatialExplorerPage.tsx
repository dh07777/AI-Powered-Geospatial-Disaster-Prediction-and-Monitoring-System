import { useEffect, useState } from "react";
import { MapPin, Search } from "lucide-react";
import { api } from "../lib/api";
import { Card, ErrorBanner, LoadingSpinner } from "../components/ui";
import { LeafletRiskMap } from "../components/LeafletRiskMap";
import type { DisasterEvent, Region } from "../types/api";

export function GeospatialExplorerPage() {
  const [regions, setRegions] = useState<Region[]>([]);
  const [events, setEvents] = useState<DisasterEvent[]>([]);
  const [heatmap, setHeatmap] = useState<any[]>([]);
  const [clusters, setClusters] = useState<any[]>([]);
  const [spatialJoin, setSpatialJoin] = useState<any[]>([]);
  const [rasters, setRasters] = useState<any[]>([]);
  const [selectedRegion, setSelectedRegion] = useState<Region | null>(null);
  const [latInput, setLatInput] = useState("26.1445");
  const [lonInput, setLonInput] = useState("91.7362");
  const [epsKm, setEpsKm] = useState(250);
  const [proximityResult, setProximityResult] = useState<any>(null);
  const [focusPoint, setFocusPoint] = useState<{ lat: number; lon: number } | null>(null);
  const [layers, setLayers] = useState({
    regions: true,
    events: true,
    heatmap: true,
    clusters: true,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api.regions(),
      api.disasters({ page_size: 100 }),
      api.geoHeatmap(),
      api.geoClusters(undefined, epsKm),
      api.geoSpatialJoin(),
      api.geoRasters(),
    ])
      .then(([regs, evs, hm, cl, sj, ras]) => {
        setRegions(regs);
        setEvents(evs.items);
        setHeatmap(hm.points);
        setClusters(cl.clusters);
        setSpatialJoin(sj.regions);
        setRasters(ras.rasters);
        if (regs.length > 0) setSelectedRegion(regs[0]);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const runSearch = async (lat: number, lon: number) => {
    setFocusPoint({ lat, lon });
    try {
      const res = await api.geoSearch(lat, lon, 300);
      setProximityResult(res);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const updateClusters = async (newEps: number) => {
    setEpsKm(newEps);
    const cl = await api.geoClusters(undefined, newEps);
    setClusters(cl.clusters);
  };

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorBanner message={error} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">Geospatial Risk Explorer</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Interactive multi-layer map with GeoPandas spatial joins, DBSCAN clustering, PyProj
            proximity search, and GeoTIFF terrain raster stats.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {(["regions", "events", "heatmap", "clusters"] as const).map((key) => (
            <label
              key={key}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 px-2.5 py-1.5 dark:border-slate-700"
            >
              <input
                type="checkbox"
                checked={layers[key]}
                onChange={(e) => setLayers({ ...layers, [key]: e.target.checked })}
              />
              <span className="capitalize">{key}</span>
            </label>
          ))}
        </div>
      </div>

      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="text-[11px] text-slate-400">Latitude</label>
            <input
              value={latInput}
              onChange={(e) => setLatInput(e.target.value)}
              className="mt-1 block w-32 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
            />
          </div>
          <div>
            <label className="text-[11px] text-slate-400">Longitude</label>
            <input
              value={lonInput}
              onChange={(e) => setLonInput(e.target.value)}
              className="mt-1 block w-32 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
            />
          </div>
          <button
            onClick={() => runSearch(Number(latInput), Number(lonInput))}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500"
          >
            <Search className="h-3.5 w-3.5" /> Coordinate Proximity Search
          </button>
          <div className="ml-auto flex items-center gap-2 text-xs">
            <span className="text-slate-400">DBSCAN Radius: {epsKm} km</span>
            <input
              type="range"
              min={50}
              max={800}
              step={50}
              value={epsKm}
              onChange={(e) => updateClusters(Number(e.target.value))}
            />
          </div>
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <LeafletRiskMap
            regions={regions}
            events={events}
            heatmapPoints={heatmap}
            clusters={clusters}
            showRegions={layers.regions}
            showEvents={layers.events}
            showHeatmap={layers.heatmap}
            showClusters={layers.clusters}
            focusPoint={focusPoint}
            onSelectRegion={(r) => setSelectedRegion(r)}
            onMapClick={(lat, lon) => {
              setLatInput(String(lat));
              setLonInput(String(lon));
              runSearch(lat, lon);
            }}
            heightClass="h-[480px]"
          />
        </div>

        <div className="space-y-4">
          <Card>
            <h2 className="mb-2 flex items-center gap-1.5 text-sm font-bold">
              <MapPin className="h-4 w-4 text-cyan-500" />
              {selectedRegion ? selectedRegion.name : "Select a Region"}
            </h2>
            {selectedRegion && (
              <div className="space-y-1.5 text-xs text-slate-400">
                <p>
                  Country: <strong className="text-slate-200">{selectedRegion.country}</strong> (
                  {selectedRegion.code})
                </p>
                <p>
                  Population:{" "}
                  <strong className="text-slate-200">
                    {selectedRegion.population.toLocaleString()}
                  </strong>
                </p>
                <p>
                  Mean Elevation:{" "}
                  <strong className="text-slate-200">{selectedRegion.elevation_mean_m} m</strong> ·
                  Slope:{" "}
                  <strong className="text-slate-200">{selectedRegion.slope_mean_deg}°</strong>
                </p>
                <p>
                  Land Cover:{" "}
                  <strong className="text-slate-200">{selectedRegion.land_cover_type}</strong>
                </p>
              </div>
            )}
          </Card>

          {proximityResult && (
            <Card>
              <h3 className="text-sm font-bold">Proximity Analysis (300 km)</h3>
              <p className="mt-1 text-xs text-slate-400">
                Nearest Basin:{" "}
                <strong className="text-slate-200">
                  {proximityResult.nearest_region?.name || "None"}
                </strong>{" "}
                ({proximityResult.nearest_region?.distance_km ?? "-"} km)
              </p>
              <p className="mt-1 text-xs text-cyan-400">
                {proximityResult.nearby_events_count} historical/live events within radius
              </p>
              <div className="mt-2 max-h-40 space-y-1 overflow-y-auto text-[11px]">
                {proximityResult.nearby_events.slice(0, 6).map((ev: any) => (
                  <div key={ev.id} className="rounded bg-slate-800/70 px-2 py-1">
                    {ev.title} — <strong>{ev.distance_km} km</strong> ({ev.severity})
                  </div>
                ))}
              </div>
            </Card>
          )}

          <Card>
            <h3 className="mb-2 text-sm font-bold">GeoTIFF Elevation / Terrain Rasters</h3>
            {rasters.length === 0 ? (
              <p className="text-xs text-slate-400">No GeoTIFF rasters registered.</p>
            ) : (
              rasters.map((r) => (
                <div key={r.dataset_id} className="space-y-1 text-xs text-slate-300">
                  <p className="font-semibold">{r.file_name}</p>
                  <p className="text-slate-400">
                    CRS: {r.crs} · {r.width}×{r.height} px
                  </p>
                  {r.band1_stats && (
                    <p className="text-cyan-400">
                      Min: {r.band1_stats.min} | Mean: {r.band1_stats.mean} | Max:{" "}
                      {r.band1_stats.max}
                    </p>
                  )}
                </div>
              ))
            )}
          </Card>
        </div>
      </div>

      <Card>
        <h2 className="mb-2 text-sm font-bold">GeoPandas Spatial Join — Events per Basin</h2>
        <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-5">
          {spatialJoin.slice(0, 10).map((item) => (
            <div
              key={item.region_id}
              className="rounded-lg border border-slate-800 bg-slate-900/60 p-2.5 text-xs"
            >
              <p className="font-semibold">{item.name}</p>
              <p className="text-slate-400">{item.country}</p>
              <p className="mt-1 text-cyan-400">{item.joined_event_count} joined events</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

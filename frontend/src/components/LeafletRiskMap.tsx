import { useEffect, useRef } from "react";
import L from "leaflet";
import type { DisasterEvent, Region } from "../types/api";

interface HeatmapPoint {
  id: number;
  latitude: number;
  longitude: number;
  intensity: number;
  risk_score: number;
  risk_category: string;
  hazard_type: string;
}

interface ClusterPoint {
  cluster_id: number;
  event_count: number;
  centroid_lat: number;
  centroid_lon: number;
  hazard_types: string[];
}

interface Props {
  regions: Region[];
  events: DisasterEvent[];
  heatmapPoints?: HeatmapPoint[];
  clusters?: ClusterPoint[];
  showRegions?: boolean;
  showEvents?: boolean;
  showHeatmap?: boolean;
  showClusters?: boolean;
  focusPoint?: { lat: number; lon: number } | null;
  onSelectRegion?: (region: Region) => void;
  onMapClick?: (lat: number, lon: number) => void;
  heightClass?: string;
}

const SEVERITY_COLORS: Record<string, string> = {
  low: "#10b981",
  moderate: "#f59e0b",
  high: "#f97316",
  critical: "#f43f5e",
};

export function LeafletRiskMap({
  regions,
  events,
  heatmapPoints = [],
  clusters = [],
  showRegions = true,
  showEvents = true,
  showHeatmap = true,
  showClusters = true,
  focusPoint = null,
  onSelectRegion,
  onMapClick,
  heightClass = "h-[460px]",
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [21.0, 45.0],
      zoom: 2,
      minZoom: 2,
      worldCopyJump: true,
    });

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    map.on("click", (e: L.LeafletMouseEvent) => {
      onMapClick?.(Number(e.latlng.lat.toFixed(4)), Number(e.latlng.lng.toFixed(4)));
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();

    if (showRegions) {
      regions.forEach((reg) => {
        if (reg.geometry_geojson && reg.geometry_geojson.type) {
          const poly = L.geoJSON(reg.geometry_geojson, {
            style: {
              color: "#38bdf8",
              weight: 1.5,
              fillColor: "#0284c7",
              fillOpacity: 0.14,
            },
          });
          poly.bindPopup(
            `<div style="font-size:12px">
              <strong>${reg.name}</strong> (${reg.country})<br/>
              Code: ${reg.code}<br/>
              Elev: ${reg.elevation_mean_m} m | Slope: ${reg.slope_mean_deg}°<br/>
              Pop: ${reg.population.toLocaleString()}
            </div>`
          );
          poly.on("click", () => onSelectRegion?.(reg));
          poly.addTo(group);
        }
      });
    }

    if (showHeatmap) {
      heatmapPoints.forEach((pt) => {
        const color = SEVERITY_COLORS[pt.risk_category] || "#38bdf8";
        L.circleMarker([pt.latitude, pt.longitude], {
          radius: 8 + pt.intensity * 16,
          color,
          weight: 1,
          fillColor: color,
          fillOpacity: 0.35,
        })
          .bindPopup(
            `<div style="font-size:12px">
              <strong>Risk Heatmap Point</strong><br/>
              Hazard: ${pt.hazard_type}<br/>
              Score: ${pt.risk_score}/100 (${pt.risk_category.toUpperCase()})
            </div>`
          )
          .addTo(group);
      });
    }

    if (showEvents) {
      events.forEach((ev) => {
        const color = SEVERITY_COLORS[ev.severity] || "#eab308";
        L.circleMarker([ev.latitude, ev.longitude], {
          radius: 5.5,
          color: "#0f172a",
          weight: 1,
          fillColor: color,
          fillOpacity: 0.9,
        })
          .bindPopup(
            `<div style="font-size:12px">
              <strong>${ev.title}</strong><br/>
              Hazard: ${ev.hazard_type} | Severity: ${ev.severity}<br/>
              Origin: ${ev.data_origin}<br/>
              Source: ${ev.source_name}
            </div>`
          )
          .addTo(group);
      });
    }

    if (showClusters) {
      clusters.forEach((c) => {
        L.circle([c.centroid_lat, c.centroid_lon], {
          radius: 90000,
          color: "#a855f7",
          dashArray: "5,5",
          weight: 2,
          fillColor: "#a855f7",
          fillOpacity: 0.1,
        })
          .bindPopup(
            `<div style="font-size:12px">
              <strong>DBSCAN Cluster #${c.cluster_id}</strong><br/>
              Events: ${c.event_count}<br/>
              Hazards: ${c.hazard_types.join(", ")}
            </div>`
          )
          .addTo(group);
      });
    }

    if (focusPoint && mapRef.current) {
      L.marker([focusPoint.lat, focusPoint.lon])
        .bindPopup(`Target Coordinate (${focusPoint.lat.toFixed(3)}, ${focusPoint.lon.toFixed(3)})`)
        .addTo(group);
      mapRef.current.setView([focusPoint.lat, focusPoint.lon], 6, { animate: true });
    }
  }, [
    regions,
    events,
    heatmapPoints,
    clusters,
    showRegions,
    showEvents,
    showHeatmap,
    showClusters,
    focusPoint,
  ]);

  return (
    <div className="relative overflow-hidden rounded-xl border border-slate-800">
      <div ref={containerRef} className={`w-full ${heightClass}`} />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 bg-slate-900/95 px-3 py-2 text-[11px] text-slate-300">
        <div className="flex flex-wrap items-center gap-3">
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" /> Low
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Moderate
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-orange-500" /> High
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-500" /> Critical
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-sm border border-sky-400 bg-sky-500/30" /> Admin Region
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full border border-dashed border-purple-400" /> DBSCAN Cluster
          </span>
        </div>
        <span className="text-slate-400">Click map to inspect coordinates</span>
      </div>
    </div>
  );
}

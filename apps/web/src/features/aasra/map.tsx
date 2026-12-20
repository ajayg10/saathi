"use client";

import * as React from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

export interface MapPoint {
  id: string;
  lat: number;
  lon: number;
  kind: "case" | "shelter" | "van" | "pin";
  label: string;
  selected?: boolean;
}

const COLORS = { case: "#B5473F", shelter: "#2F6FAD", van: "#0E2A47", pin: "#B5473F" };

export default function AasraMap({
  points,
  onPick,
  onSelect,
  className = "h-80",
}: {
  points: MapPoint[];
  onPick?: (lat: number, lon: number) => void;
  onSelect?: (id: string) => void;
  className?: string;
}) {
  const el = React.useRef<HTMLDivElement>(null);
  const map = React.useRef<L.Map | null>(null);
  const layer = React.useRef<L.LayerGroup | null>(null);
  const handlers = React.useRef({ onPick, onSelect });
  handlers.current = { onPick, onSelect };

  React.useEffect(() => {
    if (!el.current) return;
    const m = L.map(el.current).setView([28.62, 77.21], 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(m);
    m.on("click", (e: L.LeafletMouseEvent) => handlers.current.onPick?.(e.latlng.lat, e.latlng.lng));
    layer.current = L.layerGroup().addTo(m);
    map.current = m;
    return () => {
      m.remove();
      map.current = null;
    };
  }, []);

  React.useEffect(() => {
    const group = layer.current;
    if (!group) return;
    group.clearLayers();
    for (const p of points) {
      L.circleMarker([p.lat, p.lon], {
        radius: p.kind === "case" ? (p.selected ? 11 : 8) : 6,
        color: COLORS[p.kind],
        fillColor: COLORS[p.kind],
        fillOpacity: p.kind === "shelter" ? 0.35 : 0.85,
        weight: p.selected ? 3 : 1,
      })
        .bindTooltip(p.label)
        .on("click", () => handlers.current.onSelect?.(p.id))
        .addTo(group);
    }
    const pin = points.find((p) => p.kind === "pin");
    if (pin) map.current?.setView([pin.lat, pin.lon], Math.max(map.current.getZoom(), 14));
  }, [points]);

  return <div ref={el} className={`${className} w-full rounded-xl border border-[var(--border)]`} />;
}

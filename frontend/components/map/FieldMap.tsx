"use client";

import { useEffect, useRef, useState } from "react";
import { useFieldsGeoJSON } from "@/services/fieldService";
import type { Filters } from "@/components/map/MapFilters";

const STRESS_COLORS: Record<string, string> = {
  HEALTHY:         "#22c55e",
  MILD_STRESS:     "#facc15",
  MODERATE_STRESS: "#f97316",
  SEVERE_STRESS:   "#ef4444",
  NO_DATA:         "#94a3b8",
};

interface Props {
  filters: Filters;
  selectedFieldId?: string | null;
  onSelectField?: (id: string) => void;
  flyToFieldId?: string | null;
}

export default function FieldMap({ filters, selectedFieldId, onSelectField, flyToFieldId }: Props) {
  const mapRef = useRef<any>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const resizeObserverRef = useRef<ResizeObserver | null>(null);
  const layersByIdRef = useRef<Record<string, any>>({});
  const onSelectFieldRef = useRef(onSelectField);
  onSelectFieldRef.current = onSelectField;
  // Map init (below) is async behind a dynamic import, so a ref alone can't
  // signal the GeoJSON-layer effect to (re)run once it's ready — refs don't
  // trigger effect re-runs. If `geojson` is already warm in React Query's
  // cache when this mounts, the layer effect can fire and bail out before
  // mapRef.current is set, and since its deps are just [geojson], it never
  // gets another chance. This state flip is what lets that effect retry.
  const [mapReady, setMapReady] = useState(false);
  const { data: geojson, isLoading } = useFieldsGeoJSON(filters);

  useEffect(() => {
    // Leaflet must be dynamically imported client-side
    import("leaflet").then((L) => {
      if (!containerRef.current || mapRef.current) return;

      const map = L.map(containerRef.current, {
        center: [20.5937, 78.9629], // India center
        zoom: 5,
        zoomControl: true,
        // Leaflet's tile fade-in is driven by a requestAnimationFrame loop
        // (not CSS), so it never completes if the tab is backgrounded or
        // throttled during load — tiles stay stuck at opacity:0 forever
        // even though they've fully loaded. Disable it so tiles render
        // as soon as they arrive.
        fadeAnimation: false,
      });

      // Dark base tile layer
      L.tileLayer(
        "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
        {
          attribution:
            '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> contributors &copy; <a href="https://carto.com/">CARTO</a>',
          subdomains: "abcd",
          maxZoom: 20,
        }
      ).addTo(map);

      mapRef.current = map;

      // Leaflet reads the container's size once, at construction time. If
      // the container hasn't reached its final CSS-computed size yet (grid/
      // flex layouts settling, a Suspense boundary resolving, a dynamic
      // import swapping in), the map renders at a small, stale size and
      // the tile layer only covers that area — the rest of the container
      // stays blank. A ResizeObserver keeps the map's internal size in
      // sync with the container for as long as it's mounted, not just once.
      map.invalidateSize();
      requestAnimationFrame(() => map.invalidateSize());

      const resizeObserver = new ResizeObserver(() => {
        map.invalidateSize();
      });
      resizeObserver.observe(containerRef.current);
      resizeObserverRef.current = resizeObserver;
      setMapReady(true);
    });

    return () => {
      if (resizeObserverRef.current) {
        resizeObserverRef.current.disconnect();
        resizeObserverRef.current = null;
      }
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
      setMapReady(false);
    };
  }, []);

  // Add GeoJSON layer when data loads
  useEffect(() => {
    if (!mapReady || !mapRef.current || !geojson) return;

    import("leaflet").then((L) => {
      // Remove existing layers
      mapRef.current.eachLayer((layer: any) => {
        if (layer._isFieldLayer) {
          mapRef.current.removeLayer(layer);
        }
      });

      layersByIdRef.current = {};

      const layer = L.geoJSON(geojson as any, {
        style: (feature: any) => {
          const stressClass = feature?.properties?.latest_stress_class ?? "NO_DATA";
          const isSelected = feature?.properties?.id === selectedFieldId;
          return {
            fillColor: STRESS_COLORS[stressClass] ?? STRESS_COLORS["NO_DATA"],
            fillOpacity: isSelected ? 0.8 : 0.6,
            color: isSelected ? "#facc15" : "#1e293b",
            weight: isSelected ? 3 : 1,
          };
        },
        onEachFeature: (feature: any, featureLayer: any) => {
          const p = feature.properties;
          layersByIdRef.current[p.id] = featureLayer;
          featureLayer.bindPopup(`
            <div class="text-xs space-y-1 min-w-[160px]">
              <div class="font-semibold text-sm">${p.field_name}</div>
              <div class="text-slate-300">Crop: ${p.crop ?? "—"}</div>
              <div class="text-slate-300">District: ${p.district ?? "—"}</div>
              <div class="text-slate-300">Area: ${p.area_ha ? p.area_ha + " ha" : "—"}</div>
              ${p.is_demo ? '<div class="text-yellow-400 text-[10px]">Demo data</div>' : ""}
              <a href="/fields/${p.id}" class="text-brand-400 underline text-[11px]">View full details →</a>
            </div>
          `);
          featureLayer.on("click", () => {
            onSelectFieldRef.current?.(p.id);
          });
        },
      });

      (layer as any)._isFieldLayer = true;
      layer.addTo(mapRef.current);

      if (geojson.features?.length > 0) {
        try {
          mapRef.current.fitBounds(layer.getBounds(), { padding: [20, 20] });
        } catch {
          // No bounds if no polygon features
        }
      }
    });
  }, [geojson, mapReady, selectedFieldId]);

  // Fly to a field when requested externally (e.g. clicked in a table)
  useEffect(() => {
    if (!flyToFieldId || !mapReady || !mapRef.current) return;
    const targetLayer = layersByIdRef.current[flyToFieldId];
    if (!targetLayer) return;
    try {
      mapRef.current.fitBounds(targetLayer.getBounds(), { padding: [60, 60], maxZoom: 15 });
      targetLayer.openPopup();
    } catch {
      // No bounds available for this feature
    }
  }, [flyToFieldId, mapReady, geojson]);

  return (
    <div className="relative w-full h-full">
      {isLoading && (
        <div className="absolute inset-0 flex items-center justify-center bg-surface/70 z-10 rounded-xl">
          <span className="text-slate-400 text-sm">Loading field data...</span>
        </div>
      )}
      <div ref={containerRef} className="w-full h-full rounded-xl" />
    </div>
  );
}

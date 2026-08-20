"use client";

import { useEffect, useRef, useState } from "react";
import type { FieldGeometry } from "@/services/fieldService";

interface Props {
  geometry: FieldGeometry;
  centerLat: number;
  centerLon: number;
}

export default function NewFieldPreviewMap({ geometry, centerLat, centerLon }: Props) {
  const mapRef = useRef<any>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const layerRef = useRef<any>(null);
  const resizeObserverRef = useRef<ResizeObserver | null>(null);
  // See FieldMap.tsx for why this needs to be state, not just a ref: map
  // init below is async, and the boundary-drawing effect's ref-only check
  // can otherwise run and bail out before the map exists, with no dep
  // change left to make it retry.
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    import("leaflet").then((L) => {
      if (!containerRef.current || mapRef.current) return;

      const map = L.map(containerRef.current, {
        center: [centerLat, centerLon],
        zoom: 15,
        zoomControl: true,
        // See FieldMap.tsx — Leaflet's JS-driven fade-in can get stuck at
        // opacity:0 if the tab isn't visible/composited when tiles load.
        fadeAnimation: false,
      });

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
      map.invalidateSize();
      requestAnimationFrame(() => map.invalidateSize());

      const resizeObserver = new ResizeObserver(() => map.invalidateSize());
      resizeObserver.observe(containerRef.current);
      resizeObserverRef.current = resizeObserver;
      setMapReady(true);
    });

    return () => {
      resizeObserverRef.current?.disconnect();
      resizeObserverRef.current = null;
      mapRef.current?.remove();
      mapRef.current = null;
      setMapReady(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Redraw the boundary and recenter whenever the generated geometry changes.
  useEffect(() => {
    if (!mapReady || !mapRef.current) return;

    import("leaflet").then((L) => {
      const map = mapRef.current;
      if (!map) return;

      if (layerRef.current) {
        map.removeLayer(layerRef.current);
      }

      const layer = L.geoJSON(geometry as any, {
        style: {
          color: "#4ade80",
          weight: 2,
          fillColor: "#4ade80",
          fillOpacity: 0.25,
        },
      });
      layer.addTo(map);
      layerRef.current = layer;

      map.setView([centerLat, centerLon], map.getZoom());
    });
  }, [geometry, centerLat, centerLon, mapReady]);

  return <div ref={containerRef} className="w-full h-full rounded-xl" />;
}

"use client";

import { useEffect, useRef, useState } from "react";

interface Props {
  points: [number, number][]; // [lat, lon]
  onAddPoint: (lat: number, lon: number) => void;
  centerLat: number;
  centerLon: number;
}

export default function FieldDrawMap({ points, onAddPoint, centerLat, centerLon }: Props) {
  const mapRef = useRef<any>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const layerRef = useRef<any>(null);
  const resizeObserverRef = useRef<ResizeObserver | null>(null);
  const onAddPointRef = useRef(onAddPoint);
  onAddPointRef.current = onAddPoint;
  // See FieldMap.tsx for why this needs to be state, not just a ref.
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    import("leaflet").then((L) => {
      if (!containerRef.current || mapRef.current) return;

      const map = L.map(containerRef.current, {
        center: [centerLat, centerLon],
        zoom: 15,
        zoomControl: true,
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

      map.on("click", (e: any) => {
        onAddPointRef.current(e.latlng.lat, e.latlng.lng);
      });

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

  // Redraw vertices + boundary whenever the point list changes.
  useEffect(() => {
    if (!mapReady || !mapRef.current) return;

    import("leaflet").then((L) => {
      const map = mapRef.current;
      if (!map) return;

      if (layerRef.current) {
        map.removeLayer(layerRef.current);
      }

      const group = L.layerGroup();

      points.forEach(([lat, lon], i) => {
        L.circleMarker([lat, lon], {
          radius: 5,
          color: "#4ade80",
          fillColor: "#4ade80",
          fillOpacity: 1,
          weight: 2,
        })
          .bindTooltip(String(i + 1), { permanent: false })
          .addTo(group);
      });

      if (points.length >= 3) {
        L.polygon(points, {
          color: "#4ade80",
          weight: 2,
          fillColor: "#4ade80",
          fillOpacity: 0.25,
        }).addTo(group);
      } else if (points.length === 2) {
        L.polyline(points, { color: "#4ade80", weight: 2 }).addTo(group);
      }

      group.addTo(map);
      layerRef.current = group;
    });
  }, [points, mapReady]);

  return <div ref={containerRef} className="w-full h-full rounded-xl cursor-crosshair" />;
}

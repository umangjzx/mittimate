"use client";

import { useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useCreateField, type FarmerOption } from "@/services/fieldService";
import { useCurrentUser } from "@/services/authService";
import { FarmerPicker } from "@/features/fields/FarmerPicker";
import { squareFieldGeometry, drawnFieldGeometry } from "@/features/fields/squareFieldGeometry";
import { extractErrorMessage } from "@/lib/apiError";

const NewFieldPreviewMap = dynamic(() => import("@/components/map/NewFieldPreviewMap"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full bg-surface flex items-center justify-center text-slate-500 text-sm rounded-xl">
      Loading map...
    </div>
  ),
});

const FieldDrawMap = dynamic(() => import("@/components/map/FieldDrawMap"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full bg-surface flex items-center justify-center text-slate-500 text-sm rounded-xl">
      Loading map...
    </div>
  ),
});

const CROPS = ["MAIZE", "SORGHUM", "COTTON", "GROUNDNUT", "RICE", "SUGARCANE", "WHEAT"];
const SEASONS = ["KHARIF", "RABI", "ZAID", "ANNUAL", "OTHER"];
// Must match require_officer_or_above, which guards POST /fields
const FIELD_CREATOR_ROLES = ["ADMIN", "AGRONOMIST", "FIELD_OFFICER"];

export function NewFieldForm() {
  const router = useRouter();
  const { data: currentUser, isLoading: userLoading } = useCurrentUser();
  const createField = useCreateField();

  const [farmer, setFarmer] = useState<FarmerOption | null>(null);
  const [fieldName, setFieldName] = useState("");
  const [crop, setCrop] = useState("MAIZE");
  const [cropVariety, setCropVariety] = useState("");
  const [sowingDate, setSowingDate] = useState("");
  const [season, setSeason] = useState("KHARIF");
  const [district, setDistrict] = useState("");
  const [state, setState] = useState("Maharashtra");
  const [taluka, setTaluka] = useState("");
  const [village, setVillage] = useState("");
  const [soilType, setSoilType] = useState("");
  const [notes, setNotes] = useState("");
  const [centerLat, setCenterLat] = useState("20.0");
  const [centerLon, setCenterLon] = useState("73.78");
  const [sideMeters, setSideMeters] = useState("1000");
  const [boundaryMode, setBoundaryMode] = useState<"draw" | "square">("draw");
  const [drawnPoints, setDrawnPoints] = useState<[number, number][]>([]);

  const parsedLat = parseFloat(centerLat);
  const parsedLon = parseFloat(centerLon);
  const parsedSide = parseFloat(sideMeters);
  const coordsValid = Number.isFinite(parsedLat) && Number.isFinite(parsedLon) && Number.isFinite(parsedSide) && parsedSide > 0;

  const squareGeometry = useMemo(
    () => (coordsValid ? squareFieldGeometry(parsedLat, parsedLon, parsedSide) : null),
    [coordsValid, parsedLat, parsedLon, parsedSide]
  );
  const drawGeometry = useMemo(() => drawnFieldGeometry(drawnPoints), [drawnPoints]);
  const geometry = boundaryMode === "draw" ? drawGeometry : squareGeometry;

  const handleAddPoint = (lat: number, lon: number) => {
    setDrawnPoints((pts) => [...pts, [lat, lon]]);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!farmer || !geometry) return;

    createField.mutate(
      {
        farmer_id: farmer.farmer_id,
        field_name: fieldName,
        geometry,
        crop,
        crop_variety: cropVariety || undefined,
        sowing_date: sowingDate || undefined,
        season,
        district: district || undefined,
        state: state || undefined,
        taluka: taluka || undefined,
        village: village || undefined,
        soil_type: soilType || undefined,
        notes: notes || undefined,
      },
      {
        onSuccess: (field: any) => router.push(`/fields/${field.id}`),
      }
    );
  };

  if (userLoading) {
    return <div className="card text-sm text-slate-500">Loading...</div>;
  }

  if (currentUser && !FIELD_CREATOR_ROLES.includes(currentUser.role)) {
    return (
      <div className="card text-sm text-slate-400">
        Fields are added by field staff. Contact an admin if you need one added.
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="grid grid-cols-1 xl:grid-cols-2 gap-6">
      <div className="space-y-5">
        <div className="card space-y-4">
          <h2 className="section-heading">Farmer</h2>
          <FarmerPicker value={farmer} onChange={setFarmer} />
        </div>

        <div className="card space-y-4">
          <h2 className="section-heading">Field details</h2>

          <div>
            <label className="text-xs text-slate-500 block mb-1">Field name</label>
            <input
              required
              value={fieldName}
              onChange={(e) => setFieldName(e.target.value)}
              className="input text-sm w-full"
              placeholder="e.g. North Wheat Plot"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-500 block mb-1">Crop</label>
              <select value={crop} onChange={(e) => setCrop(e.target.value)} className="input text-sm w-full">
                {CROPS.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-500 block mb-1">Variety (optional)</label>
              <input
                value={cropVariety}
                onChange={(e) => setCropVariety(e.target.value)}
                className="input text-sm w-full"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-500 block mb-1">Sowing date (optional)</label>
              <input
                type="date"
                value={sowingDate}
                onChange={(e) => setSowingDate(e.target.value)}
                className="input text-sm w-full"
              />
            </div>
            <div>
              <label className="text-xs text-slate-500 block mb-1">Season</label>
              <select value={season} onChange={(e) => setSeason(e.target.value)} className="input text-sm w-full">
                {SEASONS.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div className="card space-y-4">
          <h2 className="section-heading">Location</h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-500 block mb-1">District</label>
              <input value={district} onChange={(e) => setDistrict(e.target.value)} className="input text-sm w-full" />
            </div>
            <div>
              <label className="text-xs text-slate-500 block mb-1">State</label>
              <input value={state} onChange={(e) => setState(e.target.value)} className="input text-sm w-full" />
            </div>
            <div>
              <label className="text-xs text-slate-500 block mb-1">Taluka (optional)</label>
              <input value={taluka} onChange={(e) => setTaluka(e.target.value)} className="input text-sm w-full" />
            </div>
            <div>
              <label className="text-xs text-slate-500 block mb-1">Village (optional)</label>
              <input value={village} onChange={(e) => setVillage(e.target.value)} className="input text-sm w-full" />
            </div>
          </div>
          <div>
            <label className="text-xs text-slate-500 block mb-1">Soil type (optional)</label>
            <input value={soilType} onChange={(e) => setSoilType(e.target.value)} className="input text-sm w-full" />
          </div>
        </div>

        <div className="card space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="section-heading mb-0">Boundary</h2>
            <div className="flex rounded-lg border border-surface-border overflow-hidden text-xs">
              <button
                type="button"
                onClick={() => setBoundaryMode("draw")}
                className={`px-3 py-1.5 ${boundaryMode === "draw" ? "bg-brand-700/40 text-brand-200" : "text-slate-400 hover:text-slate-200"}`}
              >
                Draw boundary
              </button>
              <button
                type="button"
                onClick={() => setBoundaryMode("square")}
                className={`px-3 py-1.5 ${boundaryMode === "square" ? "bg-brand-700/40 text-brand-200" : "text-slate-400 hover:text-slate-200"}`}
              >
                Auto-generate square
              </button>
            </div>
          </div>

          {boundaryMode === "draw" ? (
            <div className="space-y-3">
              <p className="text-xs text-slate-500">
                Click points on the map (right) to trace the field's actual boundary, in order
                around its edge. Needs at least 3 points.
              </p>
              <div className="flex items-center gap-3">
                <span className="text-xs text-slate-400">
                  {drawnPoints.length} point{drawnPoints.length === 1 ? "" : "s"} placed
                </span>
                <button
                  type="button"
                  disabled={drawnPoints.length === 0}
                  onClick={() => setDrawnPoints((pts) => pts.slice(0, -1))}
                  className="text-xs text-slate-400 hover:text-slate-200 disabled:opacity-30 disabled:cursor-not-allowed"
                >
                  Undo last point
                </button>
                <button
                  type="button"
                  disabled={drawnPoints.length === 0}
                  onClick={() => setDrawnPoints([])}
                  className="text-xs text-slate-400 hover:text-red-400 disabled:opacity-30 disabled:cursor-not-allowed"
                >
                  Clear
                </button>
              </div>
              {!drawGeometry && drawnPoints.length > 0 && (
                <p className="text-xs text-amber-400">Place at least 3 points to form a boundary.</p>
              )}
            </div>
          ) : (
            <>
              <p className="text-xs text-slate-500">
                A square field boundary is generated around a center point — not a hand-traced
                survey boundary.
              </p>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="text-xs text-slate-500 block mb-1">Center latitude</label>
                  <input
                    type="number"
                    step="0.0001"
                    value={centerLat}
                    onChange={(e) => setCenterLat(e.target.value)}
                    className="input text-sm w-full"
                  />
                </div>
                <div>
                  <label className="text-xs text-slate-500 block mb-1">Center longitude</label>
                  <input
                    type="number"
                    step="0.0001"
                    value={centerLon}
                    onChange={(e) => setCenterLon(e.target.value)}
                    className="input text-sm w-full"
                  />
                </div>
                <div>
                  <label className="text-xs text-slate-500 block mb-1">Side length (m)</label>
                  <input
                    type="number"
                    step="10"
                    min="10"
                    value={sideMeters}
                    onChange={(e) => setSideMeters(e.target.value)}
                    className="input text-sm w-full"
                  />
                </div>
              </div>
            </>
          )}
        </div>

        <div>
          <label className="text-xs text-slate-500 block mb-1">Notes (optional)</label>
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="input text-sm w-full h-20"
          />
        </div>

        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={!geometry || !farmer || createField.isPending}
            className="btn-primary text-sm px-5"
          >
            {createField.isPending ? "Creating..." : "Create Field"}
          </button>
          {!createField.isPending && (!farmer || !geometry) && (
            <span className="text-xs text-slate-500">
              {!farmer ? "Choose a farmer first." : "Set the field boundary first."}
            </span>
          )}
          {createField.isError && (
            <span className="text-xs text-red-400">
              {extractErrorMessage(createField.error, "Failed to create field.")}
            </span>
          )}
        </div>
      </div>

      <div className="h-[420px] xl:h-auto xl:min-h-[520px] rounded-xl overflow-hidden border border-surface-border">
        {boundaryMode === "draw" ? (
          <FieldDrawMap
            points={drawnPoints}
            onAddPoint={handleAddPoint}
            centerLat={coordsValid ? parsedLat : 20.0}
            centerLon={coordsValid ? parsedLon : 73.78}
          />
        ) : geometry ? (
          <NewFieldPreviewMap geometry={geometry} centerLat={parsedLat} centerLon={parsedLon} />
        ) : (
          <div className="w-full h-full bg-surface flex items-center justify-center text-slate-500 text-sm">
            Enter valid coordinates to preview the boundary.
          </div>
        )}
      </div>
    </form>
  );
}

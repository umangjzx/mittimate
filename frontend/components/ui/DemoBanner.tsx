"use client";

import { FlaskConical, X } from "lucide-react";
import { useState } from "react";
import { useSystemHealth } from "@/services/systemService";

export function DemoBanner() {
  const [dismissed, setDismissed] = useState(false);
  const { data: health } = useSystemHealth();

  if (dismissed || !health?.demo_mode) return null;

  return (
    <div className="demo-banner justify-between" role="status" aria-live="polite">
      <div className="flex items-center gap-2">
        <FlaskConical size={14} className="text-yellow-400 flex-shrink-0" />
        <span>
          <strong>Demo Mode Active</strong> — All satellite data and ML predictions shown are
          synthetic and clearly labeled. No real imagery is being used. Set{" "}
          <code className="bg-yellow-900/50 px-1 rounded text-xs">DEMO_MODE=false</code> and
          configure GEE credentials to use real satellite data.
        </span>
      </div>
      <button
        onClick={() => setDismissed(true)}
        aria-label="Dismiss demo mode banner"
        className="p-1 rounded hover:bg-yellow-800/30 transition-colors flex-shrink-0"
      >
        <X size={12} />
      </button>
    </div>
  );
}

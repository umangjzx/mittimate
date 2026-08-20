"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { apiClient } from "@/services/api";
import { Sprout, Loader2, AlertCircle, FlaskConical } from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("demo@crophealth.platform");
  const [password, setPassword] = useState("demo1234");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const res = await apiClient.post("/auth/login", { email, password });
      const { access_token, refresh_token } = res.data;
      localStorage.setItem("access_token", access_token);
      localStorage.setItem("refresh_token", refresh_token);
      router.push("/");
    } catch (err: any) {
      const msg =
        err?.response?.data?.message ?? "Login failed. Check your credentials.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-surface flex items-center justify-center p-4">
      <div className="w-full max-w-sm space-y-8">
        {/* Logo */}
        <div className="flex flex-col items-center gap-3">
          <div className="w-12 h-12 rounded-2xl bg-brand-600 flex items-center justify-center shadow-lg">
            <Sprout size={22} className="text-white" />
          </div>
          <div className="text-center">
            <h1 className="text-xl font-semibold text-slate-100">MittiMate</h1>
            <p className="text-sm text-slate-400 mt-1">Satellite-Based Crop Stress Detection &amp; Intercropping Advisor</p>
          </div>
        </div>

        {/* Demo banner */}
        <div className="demo-banner">
          <FlaskConical size={13} className="text-yellow-400 flex-shrink-0" />
          <span>Demo mode — use <code className="bg-yellow-900/50 px-1 rounded text-xs">demo@crophealth.platform</code> / <code className="bg-yellow-900/50 px-1 rounded text-xs">demo1234</code></span>
        </div>

        {/* Form */}
        <form onSubmit={handleLogin} className="card space-y-4">
          <h2 className="text-base font-medium text-slate-200">Sign In</h2>

          <div className="space-y-1">
            <label htmlFor="email" className="text-xs text-slate-400 font-medium">
              Email
            </label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input"
              placeholder="you@example.com"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="password" className="text-xs text-slate-400 font-medium">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input"
              placeholder="••••••••"
            />
          </div>

          {error && (
            <div className="flex items-start gap-2 text-sm text-red-400 bg-red-900/20 border border-red-800/40 rounded-lg p-3">
              <AlertCircle size={14} className="flex-shrink-0 mt-0.5" />
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="btn-primary w-full flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Signing in...
              </>
            ) : (
              "Sign In"
            )}
          </button>
        </form>

        <p className="text-center text-xs text-slate-600">
          Run{" "}
          <code className="bg-surface-card px-1 rounded">make db-seed-demo</code>{" "}
          to create demo credentials.
        </p>
      </div>
    </div>
  );
}

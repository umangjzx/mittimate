"use client";

import { Suspense, useState } from "react";
import { UserTable } from "@/features/admin/UserTable";
import { UserFilters, UserFiltersState } from "@/features/admin/UserFilters";
import { useCreateUser } from "@/services/userService";
import { Plus, X } from "lucide-react";
import { extractErrorMessage } from "@/lib/apiError";

const ROLES = ["ADMIN", "AGRONOMIST", "FIELD_OFFICER", "FARMER", "RESEARCHER", "VIEWER"];

function AddUserForm({ onClose }: { onClose: () => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("VIEWER");
  const createUser = useCreateUser();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    createUser.mutate(
      { name, email, password, role },
      { onSuccess: onClose }
    );
  };

  return (
    <form onSubmit={handleSubmit} className="card flex items-end gap-3 flex-wrap">
      <div className="flex-1 min-w-[140px]">
        <label className="text-xs text-slate-500 block mb-1">Name</label>
        <input
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="input text-sm h-8 py-0 w-full"
        />
      </div>
      <div className="flex-1 min-w-[180px]">
        <label className="text-xs text-slate-500 block mb-1">Email</label>
        <input
          required
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="input text-sm h-8 py-0 w-full"
        />
      </div>
      <div className="flex-1 min-w-[140px]">
        <label className="text-xs text-slate-500 block mb-1">Password</label>
        <input
          required
          type="password"
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="input text-sm h-8 py-0 w-full"
        />
      </div>
      <div className="w-36">
        <label className="text-xs text-slate-500 block mb-1">Role</label>
        <select
          value={role}
          onChange={(e) => setRole(e.target.value)}
          className="input text-sm h-8 py-0 w-full"
        >
          {ROLES.map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
      </div>
      <button type="submit" disabled={createUser.isPending} className="btn-primary text-sm h-8 px-4">
        {createUser.isPending ? "Adding..." : "Add"}
      </button>
      <button type="button" onClick={onClose} className="text-sm text-slate-500 hover:text-slate-300 h-8 px-2">
        Cancel
      </button>
      {createUser.isError && (
        <div className="w-full text-xs text-red-400">
          {extractErrorMessage(createUser.error, "Failed to add user.")}
        </div>
      )}
    </form>
  );
}

export function UsersPageClient() {
  const [filters, setFilters] = useState<UserFiltersState>({});
  const [showAddForm, setShowAddForm] = useState(false);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">Users</h1>
          <p className="text-slate-400 text-sm mt-1">
            Manage platform user accounts, roles, and access.
          </p>
        </div>
        <button
          onClick={() => setShowAddForm((v) => !v)}
          className="btn-primary text-sm flex items-center gap-1.5"
        >
          {showAddForm ? <X size={14} /> : <Plus size={14} />}
          {showAddForm ? "Cancel" : "Add User"}
        </button>
      </div>

      {showAddForm && <AddUserForm onClose={() => setShowAddForm(false)} />}

      <UserFilters filters={filters} onChange={setFilters} />

      <Suspense fallback={
        <div className="space-y-2">
          {Array(5).fill(0).map((_, i) => (
            <div key={i} className="card h-14 animate-pulse" />
          ))}
        </div>
      }>
        <UserTable params={filters as Record<string, string | number | boolean | undefined>} />
      </Suspense>
    </div>
  );
}

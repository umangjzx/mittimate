"use client";

import { useUsers, useUpdateUser } from "@/services/userService";
import { useCurrentUser } from "@/services/authService";
import { format } from "date-fns";
import { clsx } from "clsx";

const ROLES = ["ADMIN", "AGRONOMIST", "FIELD_OFFICER", "FARMER", "RESEARCHER", "VIEWER"];

interface Props {
  params: Record<string, string | number | boolean | undefined>;
}

export function UserTable({ params }: Props) {
  const { data, isLoading, error } = useUsers(params);
  const { data: me } = useCurrentUser();
  const updateUser = useUpdateUser();

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array(5).fill(0).map((_, i) => (
          <div key={i} className="card h-14 animate-pulse" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="card text-red-400 text-sm">
        Failed to load users. Check your connection and admin permissions.
      </div>
    );
  }

  const users = data?.items ?? [];

  if (!users.length) {
    return (
      <div className="card text-slate-500 text-sm py-8 text-center">
        No users found.
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-12 gap-4 px-4 py-2 text-xs text-slate-500 uppercase tracking-wider">
        <div className="col-span-3">Name</div>
        <div className="col-span-3">Email</div>
        <div className="col-span-2">Role</div>
        <div className="col-span-2">Status</div>
        <div className="col-span-2">Joined</div>
      </div>

      {users.map((user) => {
        const isSelf = user.id === me?.id;
        return (
          <div key={user.id} className="card grid grid-cols-12 gap-4 items-center">
            <div className="col-span-3 flex items-center gap-2 min-w-0">
              <span className="text-sm font-medium text-slate-100 truncate">{user.name}</span>
              {isSelf && (
                <span className="flex-shrink-0 text-[10px] px-1.5 py-0.5 rounded-full bg-brand-700/30 text-brand-300 border border-brand-700/40">
                  You
                </span>
              )}
            </div>

            <div className="col-span-3 text-sm text-slate-400 truncate">{user.email}</div>

            <div className="col-span-2">
              <select
                className="input text-xs h-7 py-0 w-full"
                value={user.role}
                disabled={isSelf}
                title={isSelf ? "Cannot change your own role" : undefined}
                onChange={(e) =>
                  updateUser.mutate({ userId: user.id, payload: { role: e.target.value } })
                }
              >
                {ROLES.map((r) => (
                  <option key={r} value={r}>{r}</option>
                ))}
              </select>
            </div>

            <div className="col-span-2 flex items-center gap-2">
              <span
                className={clsx(
                  "text-[10px] px-2 py-0.5 rounded-full font-medium",
                  user.is_active
                    ? "bg-green-900/30 text-green-300 border border-green-700/50"
                    : "bg-slate-800/50 text-slate-400 border border-slate-700/50"
                )}
              >
                {user.is_active ? "Active" : "Inactive"}
              </span>
              <button
                className="text-xs text-slate-500 hover:text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                disabled={isSelf}
                title={isSelf ? "Cannot deactivate your own account" : undefined}
                onClick={() =>
                  updateUser.mutate({
                    userId: user.id,
                    payload: { is_active: !user.is_active },
                  })
                }
              >
                {user.is_active ? "Deactivate" : "Activate"}
              </button>
            </div>

            <div className="col-span-2 text-xs text-slate-500">
              {format(new Date(user.created_at), "dd MMM yyyy")}
            </div>
          </div>
        );
      })}

      {data && (
        <div className="text-xs text-slate-500 text-right pt-2">
          Showing {users.length} of {data.total} users
        </div>
      )}
    </div>
  );
}

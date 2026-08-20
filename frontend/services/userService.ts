/**
 * User admin service — list and update platform users (admin-only).
 */
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "./api";

export interface AdminUser {
  id: string;
  name: string;
  email: string;
  phone?: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface PaginatedUsers {
  items: AdminUser[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export function useUsers(params?: Record<string, string | number | boolean | undefined>) {
  return useQuery({
    queryKey: ["users", params],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedUsers>("/users", { params });
      return res.data;
    },
  });
}

export interface UserUpdatePayload {
  name?: string;
  phone?: string;
  role?: string;
  is_active?: boolean;
}

export function useUpdateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({
      userId,
      payload,
    }: {
      userId: string;
      payload: UserUpdatePayload;
    }) => {
      const res = await apiClient.patch<AdminUser>(`/users/${userId}`, payload);
      return res.data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["users"] });
    },
  });
}

export interface CreateUserPayload {
  name: string;
  email: string;
  password: string;
  role: string;
}

// Admin-only creation — unlike POST /auth/register (public self-signup,
// restricted to FARMER/VIEWER), this can assign any role.
export function useCreateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: CreateUserPayload) => {
      const res = await apiClient.post<AdminUser>("/users", payload);
      return res.data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["users"] });
    },
  });
}

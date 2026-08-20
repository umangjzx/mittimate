/**
 * Auth service — current logged-in user, derived from the access token.
 */
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "./api";

export interface CurrentUser {
  id: string;
  name: string;
  email: string;
  phone?: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
}

export function useCurrentUser() {
  return useQuery({
    queryKey: ["current-user"],
    queryFn: async () => {
      const res = await apiClient.get<CurrentUser>("/auth/me");
      return res.data;
    },
    staleTime: 300_000,
    retry: false,
  });
}

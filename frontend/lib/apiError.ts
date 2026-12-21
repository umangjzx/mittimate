import { isAxiosError } from "axios";

/**
 * Surfaces the real backend error message from an axios error, covering
 * both response shapes this API returns: HTTPException-derived errors
 * (409/403/400/...) come back as {message}, Pydantic validation errors
 * (422) come back as {detail: [{msg, loc}]}.
 */
export function extractErrorMessage(error: unknown, fallback = "Something went wrong."): string {
  if (isAxiosError(error)) {
    const data = error.response?.data;
    if (typeof data?.message === "string") return data.message;
    if (Array.isArray(data?.detail)) {
      return data.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join(" ");
    }
  }
  return fallback;
}

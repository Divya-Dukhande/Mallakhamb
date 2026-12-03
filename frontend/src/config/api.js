export const API_BASE =
  import.meta.env.VITE_API_URL || "http://localhost:5000";

export function apiUrl(path) {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
}

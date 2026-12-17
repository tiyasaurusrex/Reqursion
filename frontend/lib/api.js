export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export function token() { return typeof window === "undefined" ? null : sessionStorage.getItem("reqursion_token"); }
export function setToken(value) {
  if (value) sessionStorage.setItem("reqursion_token", value);
  else sessionStorage.removeItem("reqursion_token");
}
export async function api(path, options = {}) {
  const headers = { ...(options.body ? {"Content-Type": "application/json"} : {}), ...(token() ? {Authorization: "Bearer " + token()} : {}), ...options.headers };
  const res = await fetch(API + "/api/v1" + path, { ...options, headers, cache: "no-store" });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed (" + res.status + ")");
  return data;
}
export function post(path, data = {}) { return api(path, {method: "POST", body: JSON.stringify(data)}); }

/** Calls from the browser to our own routes. */
import type { Issue } from "./types";

export type Result<T> = { ok: true; data: T } | { ok: false; status: number; message: string; issues: Issue[] };

export async function send<T>(url: string, init: RequestInit): Promise<Result<T>> {
  try {
    const response = await fetch(url, init);
    const body = await response.json().catch(() => null);
    // A stored file that could not be read comes back as an invoice with status 502.
    if (response.ok || body?.id) return { ok: true, data: body as T };
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- a full load drops every cached page
    if (response.status === 401 && url !== "/api/session") location.assign("/sign-in");
    return {
      ok: false,
      status: response.status,
      message: body?.message ?? "Something went wrong. Try again.",
      issues: body?.issues ?? [],
    };
  } catch {
    return { ok: false, status: 0, message: "No connection. Check the network and try again.", issues: [] };
  }
}

export const sendJson = <T>(url: string, body: unknown, method = "POST") =>
  send<T>(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

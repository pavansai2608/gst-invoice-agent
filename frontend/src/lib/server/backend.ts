/** Calls to the backend. Only this server holds the API key. */
import { config } from "./config";

export function backend(path: string, init: RequestInit & { duplex?: "half" } = {}, seconds = 30): Promise<Response> {
  const { backendUrl, apiKey } = config();
  return fetch(new URL(path, backendUrl), {
    ...init,
    headers: { ...init.headers, "X-API-Key": apiKey },
    cache: "no-store",
    signal: AbortSignal.timeout(seconds * 1000),
  });
}

/** One error shape for the browser: {message, issues}. */
export async function errorFrom(response: Response): Promise<Response> {
  const body = await response.json().catch(() => null);
  const detail = body?.detail ?? body?.error;
  const message = typeof detail === "string" ? detail : detail?.message;
  return Response.json(
    { message: message ?? `The service answered with error ${response.status}.`, issues: detail?.issues ?? [] },
    { status: response.status },
  );
}

/** Run a proxied call, turning an unreachable backend into a plain message. */
export async function relay(call: () => Promise<Response>): Promise<Response> {
  try {
    return await call();
  } catch (error) {
    console.error("Backend call failed:", error instanceof Error ? error.name : "unknown error");
    return Response.json({ message: "Cannot reach the invoice service. Try again.", issues: [] }, { status: 502 });
  }
}

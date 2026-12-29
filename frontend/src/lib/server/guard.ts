/** The check every API route makes first. */
import { COOKIE, isLocalHost, sameOrigin, validSession } from "../auth";
import { config } from "./config";

export function failure(status: number, message: string): Response {
  return Response.json({ message, issues: [] }, { status });
}

function cookie(request: Request, name: string): string | undefined {
  const pairs = (request.headers.get("cookie") ?? "").split(";").map((part) => part.trim().split("="));
  return pairs.find(([key]) => key === name)?.[1];
}

export function guard(request: Request): Response | null {
  const { password, publicDemo, secret } = config();
  const host = request.headers.get("host");
  if (!password && !publicDemo && !isLocalHost(host)) return failure(403, "Set REVIEW_PASSWORD to use this from another address.");
  if (password && !validSession(cookie(request, COOKIE), secret)) return failure(401, "Sign in again.");
  if (request.method !== "GET" && !sameOrigin(request.headers.get("origin"), host)) {
    return failure(403, "This request did not come from the register.");
  }
  return null;
}

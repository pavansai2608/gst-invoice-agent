/** Sign in and out. */
import { COOKIE, createSession, FailureLimiter, passwordMatches, sameOrigin, SESSION_SECONDS } from "@/lib/auth";
import { readLimited } from "@/lib/body";
import { config } from "@/lib/server/config";
import { failure } from "@/lib/server/guard";

const limiter = new FailureLimiter();

function cookie(request: Request, value: string, maxAge: number): string {
  const https = (request.headers.get("x-forwarded-proto") ?? new URL(request.url).protocol).startsWith("https");
  return `${COOKIE}=${value}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${maxAge}${https ? "; Secure" : ""}`;
}

export async function POST(request: Request) {
  if (!sameOrigin(request.headers.get("origin"), request.headers.get("host"))) {
    return failure(403, "This request did not come from the register.");
  }
  const { password, secret } = config();
  const raw = await readLimited(request, 2000);
  let body: { password?: unknown } | null = null;
  try {
    body = JSON.parse(raw ?? "");
  } catch {
    // Not JSON: handled as a missing password.
  }
  const typed = typeof body?.password === "string" ? body.password : "";
  if (!password || !typed || typed.length > 200) return failure(422, "Enter the password.");
  if (limiter.blocked()) return failure(429, "Too many wrong passwords. Wait a minute and try again.");
  if (!passwordMatches(typed, password)) {
    limiter.record();
    await new Promise((resolve) => setTimeout(resolve, 1000)); // slows down guessing
    return failure(401, "Wrong password.");
  }
  return Response.json({}, { headers: { "Set-Cookie": cookie(request, createSession(secret), SESSION_SECONDS) } });
}

export function DELETE(request: Request) {
  if (!sameOrigin(request.headers.get("origin"), request.headers.get("host"))) {
    return failure(403, "This request did not come from the register.");
  }
  return Response.json({}, { headers: { "Set-Cookie": cookie(request, "", 0) } });
}

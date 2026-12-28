/** Sign-in rules, kept free of Next.js so they can be tested on their own. */
import { createHash, createHmac, timingSafeEqual } from "node:crypto";

export const COOKIE = "gst_session";
export const SESSION_SECONDS = 12 * 60 * 60;
const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);

const digest = (value: string) => createHash("sha256").update(value).digest();
const same = (a: string, b: string) => timingSafeEqual(digest(a), digest(b));

export const passwordMatches = (typed: string, expected: string) => same(typed, expected);

/** Changing the password or the API key signs everyone out. */
const sign = (expires: string, secret: string) => createHmac("sha256", secret).update(expires).digest("hex");

export function createSession(secret: string, now = Date.now()): string {
  const expires = String(Math.floor(now / 1000) + SESSION_SECONDS);
  return `${expires}.${sign(expires, secret)}`;
}

export function validSession(token: string | undefined, secret: string, now = Date.now()): boolean {
  const [expires, signature] = (token ?? "").split(".");
  if (!expires || !signature || !same(signature, sign(expires, secret))) return false;
  return Number(expires) * 1000 > now;
}

/** Without a password the screen answers only to this computer, which also stops DNS rebinding. */
export function isLocalHost(host: string | null): boolean {
  return LOCAL_HOSTS.has((host ?? "").replace(/:\d+$/, "").toLowerCase());
}

/** A request that changes something must come from our own pages. */
export function sameOrigin(origin: string | null, host: string | null): boolean {
  try {
    return Boolean(host) && new URL(origin ?? "").host === host;
  } catch {
    return false;
  }
}

/** At most `limit` wrong passwords per window, for everyone together. */
export class FailureLimiter {
  private times: number[] = [];

  constructor(
    private limit = 10,
    private windowMs = 60_000,
  ) {}

  blocked(now = Date.now()): boolean {
    this.times = this.times.filter((time) => now - time < this.windowMs);
    return this.times.length >= this.limit;
  }

  record(now = Date.now()): void {
    this.times.push(now);
  }
}

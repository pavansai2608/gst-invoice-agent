import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { COOKIE, createSession } from "../auth";
import { guard } from "./guard";

const request = (headers: Record<string, string>, method = "GET") =>
  new Request("http://localhost/api/x", { method, headers });

beforeEach(() => {
  vi.stubEnv("BACKEND_URL", "http://backend");
  vi.stubEnv("API_KEY", "test-key");
});
afterEach(() => {
  vi.unstubAllEnvs();
});

describe("without a password", () => {
  beforeEach(() => {
    vi.stubEnv("REVIEW_PASSWORD", "");
  });

  it("answers only this computer", () => {
    expect(guard(request({ host: "localhost:8501" }))).toBeNull();
    expect(guard(request({ host: "attacker.example" }))?.status).toBe(403);
  });
});

describe("as a public demo", () => {
  beforeEach(() => {
    vi.stubEnv("PUBLIC_DEMO", "true");
    vi.stubEnv("REVIEW_PASSWORD", "a-long-password-1234");
  });

  it("answers anyone without signing in", () => {
    expect(guard(request({ host: "demo.example.com" }))).toBeNull();
  });

  it("still refuses changes sent from another site", () => {
    const from = (origin: string) => guard(request({ host: "demo.example.com", origin }, "POST"));
    expect(from("https://other.example")?.status).toBe(403);
    expect(from("https://demo.example.com")).toBeNull();
  });
});

describe("with a password", () => {
  const secret = "test-key\na-long-password-1234";
  const signedIn = { host: "demo.example.com", cookie: `${COOKIE}=${createSession(secret)}` };

  beforeEach(() => {
    vi.stubEnv("REVIEW_PASSWORD", "a-long-password-1234");
  });

  it("needs a signed-in session", () => {
    expect(guard(request({ host: "localhost" }))?.status).toBe(401);
    expect(guard(request({ host: "demo.example.com", cookie: `${COOKIE}=1.forged` }))?.status).toBe(401);
    expect(guard(request(signedIn))).toBeNull();
  });

  it("refuses changes sent from another site", () => {
    expect(guard(request(signedIn, "POST"))?.status).toBe(403);
    expect(guard(request({ ...signedIn, origin: "https://other.example" }, "POST"))?.status).toBe(403);
    expect(guard(request({ ...signedIn, origin: "https://demo.example.com" }, "POST"))).toBeNull();
  });
});

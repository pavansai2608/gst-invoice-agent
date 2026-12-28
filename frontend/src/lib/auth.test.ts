import { describe, expect, it } from "vitest";

import {
  createSession,
  FailureLimiter,
  isLocalHost,
  passwordMatches,
  sameOrigin,
  SESSION_SECONDS,
  validSession,
} from "./auth";

describe("sessions", () => {
  const now = Date.UTC(2026, 0, 1);

  it("accepts its own unexpired token only", () => {
    const token = createSession("secret", now);
    expect(validSession(token, "secret", now)).toBe(true);
    expect(validSession(token, "other secret", now)).toBe(false);
    expect(validSession(token, "secret", now + SESSION_SECONDS * 1000 + 1000)).toBe(false);
  });

  it("refuses a token whose expiry was changed", () => {
    const [expires, signature] = createSession("secret", now).split(".");
    expect(validSession(`${Number(expires) + 999}.${signature}`, "secret", now)).toBe(false);
    for (const bad of [undefined, "", "abc", "1.", ".x"]) expect(validSession(bad, "secret", now)).toBe(false);
  });

  it("compares passwords exactly", () => {
    expect(passwordMatches("a-long-password", "a-long-password")).toBe(true);
    expect(passwordMatches("a-long-passwor", "a-long-password")).toBe(false);
  });
});

it("knows this computer from other addresses", () => {
  for (const host of ["localhost:8501", "127.0.0.1", "[::1]:8501"]) expect(isLocalHost(host)).toBe(true);
  for (const host of [null, "example.com", "localhost.example.com", "192.168.1.5:8501"]) {
    expect(isLocalHost(host)).toBe(false);
  }
});

it("accepts changes only from its own pages", () => {
  expect(sameOrigin("https://demo.example.com", "demo.example.com")).toBe(true);
  expect(sameOrigin("https://evil.example.com", "demo.example.com")).toBe(false);
  expect(sameOrigin(null, "demo.example.com")).toBe(false);
  expect(sameOrigin("null", "demo.example.com")).toBe(false);
});

it("stops guessing for a while after too many wrong passwords", () => {
  const limiter = new FailureLimiter(3, 1000);
  for (let attempt = 0; attempt < 3; attempt++) limiter.record(0);
  expect(limiter.blocked(10)).toBe(true);
  expect(limiter.blocked(1001)).toBe(false);
});

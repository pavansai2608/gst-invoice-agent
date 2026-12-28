import { expect, it } from "vitest";

import { readLimited } from "./body";

const request = (body: string) => new Request("http://localhost/x", { method: "POST", body });

it("reads a small body and refuses a big one", async () => {
  expect(await readLimited(request('{"a":"₹"}'), 100)).toBe('{"a":"₹"}');
  expect(await readLimited(request("x".repeat(101)), 100)).toBeNull();
  expect(await readLimited(new Request("http://localhost/x"), 100)).toBe("");
});

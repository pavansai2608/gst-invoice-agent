import { expect, it } from "vitest";

import { isDate, isUuid, tallyQuery } from "./ids";
import { formatAmount, formatDate, formatDay } from "./format";
import { formErrors, HEADER_FIELDS, reasonError, toForm, toRequestData } from "./review";

const extraction = {
  vendor_name: "Sharma Traders",
  total: "1180.00",
  line_items: [{ description: "Paper", quantity: "2" }],
};

it("sends every field back, with blanks as null", () => {
  const data = toRequestData(toForm(extraction)) as Record<string, unknown>;
  expect(Object.keys(data).sort()).toEqual([...HEADER_FIELDS.map((f) => f.name), "line_items"].sort());
  expect(data.total).toBe("1180.00");
  expect(data.cgst).toBeNull();
  expect(data.line_items).toEqual([expect.objectContaining({ description: "Paper", quantity: "2", hsn_sac: null })]);
});

it("drops a line with nothing in it", () => {
  const form = toForm(extraction);
  form.lines.push({ key: 1, values: { description: "   " } });
  expect(toRequestData(form).line_items).toHaveLength(1);
});

it("points at values that cannot be read", () => {
  const form = toForm(extraction);
  form.header.total = "12o";
  form.header.cgst = "Rs. 1,180.50";
  form.lines[0].values.quantity = "two";
  expect(Object.keys(formErrors(form))).toEqual(["total", "0.quantity"]);
});

it("asks for a real reason", () => {
  expect(reasonError("  x ")).not.toBeNull();
  expect(reasonError("Not ours")).toBeNull();
  expect(reasonError("x".repeat(501))).not.toBeNull();
});

it("shows Indian digit grouping and unambiguous dates", () => {
  expect(formatAmount("123456.5")).toBe("1,23,456.50");
  expect(formatAmount(null)).toBe("");
  expect(formatDate("2026-04-02")).toBe("2 Apr 2026");
  expect(formatDate("soon")).toBe("");
  expect(formatDay("2026-04-02T20:00:00")).toBe("3 Apr 2026"); // already the next day in India
  expect(formatDay("2026-04-02T10:00:00Z")).toBe("2 Apr 2026");
});

it("passes on only well-formed values from the address bar", () => {
  expect(tallyQuery("2026-04-01", "1&part=x")).toBe("&from=2026-04-01");
  expect(isDate("2026-13-45")).toBe(false);
  expect(isUuid("11111111-2222-3333-4444-555555555555")).toBe(true);
  expect(isUuid("../exports/pending")).toBe(false);
});

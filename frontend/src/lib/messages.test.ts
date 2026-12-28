import { expect, it } from "vitest";

import { otherInvoice, plain } from "./messages";

const id = "4287f009-7525-4bbd-9b9a-c3de5003b9fc";

it("names fields as the screen does and hides long ids", () => {
  expect(plain("supplier_gstin is missing or could not be read.")).toBe(
    "Supplier GSTIN is missing or could not be read.",
  );
  expect(plain("cgst is negative, as on a credit note.")).toBe("CGST is negative, as on a credit note.");
  expect(plain(`Possible duplicate of invoice ${id}.`)).toBe("Possible duplicate of another invoice.");
  expect(plain("Total does not add up.")).toBe("Total does not add up.");
  expect(otherInvoice(`Possible duplicate of invoice ${id}.`)).toBe(id);
  expect(otherInvoice("A line has no tax rate.")).toBeNull();
});

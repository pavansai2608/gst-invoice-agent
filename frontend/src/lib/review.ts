/** The invoice form: its fields, and the values sent back to the backend. */
import type { Extraction, Line } from "./types";

export const LOW_CONFIDENCE = 0.8;

export type Kind = "text" | "amount" | "date";
export type Field = { name: string; label: string; kind: Kind };

const field = (name: string, label: string, kind: Kind = "text"): Field => ({ name, label, kind });

export const SUPPLIER_FIELDS = [
  field("vendor_name", "Vendor name"),
  field("supplier_gstin", "Supplier GSTIN"),
  field("buyer_gstin", "Buyer GSTIN"),
];
export const BILL_FIELDS = [
  field("invoice_number", "Invoice number"),
  field("invoice_date", "Invoice date", "date"),
  field("place_of_supply", "Place of supply"),
];
export const AMOUNT_FIELDS = [
  field("taxable_value", "Taxable value", "amount"),
  field("cgst", "CGST", "amount"),
  field("sgst", "SGST", "amount"),
  field("igst", "IGST", "amount"),
  field("cess", "Cess", "amount"),
  field("round_off", "Round off", "amount"),
  field("total", "Total", "amount"),
];
export const HEADER_FIELDS = [...SUPPLIER_FIELDS, ...BILL_FIELDS, ...AMOUNT_FIELDS];
export const LINE_FIELDS = [
  field("description", "Description"),
  field("hsn_sac", "HSN/SAC"),
  field("quantity", "Quantity", "amount"),
  field("unit_price", "Unit price", "amount"),
  field("taxable_value", "Taxable value", "amount"),
  field("tax_rate", "Tax rate %", "amount"),
];

export type Row = { key: number; values: Record<string, string> };
export type Form = { header: Record<string, string>; lines: Row[] };

export function toForm(extraction: Extraction | null): Form {
  const value = (source: Extraction | Line, name: string) => {
    const found = source[name];
    return typeof found === "string" ? found : "";
  };
  const header = Object.fromEntries(HEADER_FIELDS.map((f) => [f.name, value(extraction ?? {}, f.name)]));
  const lines = (extraction?.line_items ?? []).map((line, key) => ({
    key,
    values: Object.fromEntries(LINE_FIELDS.map((f) => [f.name, value(line, f.name)])),
  }));
  return { header, lines };
}

const orNull = (value: string) => value.trim() || null;

/** Every field is sent. Blank means empty, and rows with nothing in them are dropped. */
export function toRequestData(form: Form) {
  const header = Object.fromEntries(HEADER_FIELDS.map((f) => [f.name, orNull(form.header[f.name] ?? "")]));
  const line_items = form.lines
    .filter((row) => LINE_FIELDS.some((f) => orNull(row.values[f.name] ?? "")))
    .map((row) => Object.fromEntries(LINE_FIELDS.map((f) => [f.name, orNull(row.values[f.name] ?? "")])));
  return { ...header, line_items };
}

/** Matches what the backend accepts: digits, with commas, a currency sign or % around them. */
export function isAmount(value: string): boolean {
  const plain = value.replace(/[,₹%]/g, "").trim().replace(/^(Rs\.|Rs|INR)/, "").trim();
  return value.trim() === "" || /^-?(\d+(\.\d*)?|\.\d+)$/.test(plain);
}

/** Field id to message, for values that cannot be read. */
export function formErrors(form: Form): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const f of HEADER_FIELDS) {
    if (f.kind === "amount" && !isAmount(form.header[f.name] ?? "")) errors[f.name] = "Enter a number.";
  }
  for (const row of form.lines) {
    for (const f of LINE_FIELDS) {
      if (f.kind === "amount" && !isAmount(row.values[f.name] ?? "")) {
        errors[`${row.key}.${f.name}`] = "Enter a number.";
      }
    }
  }
  return errors;
}

export function reasonError(reason: string): string | null {
  const length = reason.trim().length;
  if (length < 3) return "Write at least 3 characters.";
  return length > 500 ? "Keep the reason under 500 characters." : null;
}

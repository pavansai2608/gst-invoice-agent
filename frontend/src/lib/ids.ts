/** Checks for values that come from the address bar. */
export const isUuid = (value: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);

export const isDate = (value: unknown): value is string =>
  typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value));

/** "&from=…&to=…" with only well-formed dates. */
export function tallyQuery(from: unknown, to: unknown): string {
  return `${isDate(from) ? `&from=${from}` : ""}${isDate(to) ? `&to=${to}` : ""}`;
}

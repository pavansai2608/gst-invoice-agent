/** Display only. Nothing here does arithmetic on money. */
const amount = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function formatAmount(value: unknown): string {
  if (typeof value !== "string" || value === "" || Number.isNaN(Number(value))) return "";
  return amount.format(Number(value));
}

const INDIA = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }); // gives 2026-04-22

/** The day in India on which something happened, as "22 Apr 2026". */
export function formatDay(timestamp: string): string {
  // The backend's times are UTC, sometimes written without saying so.
  const moment = new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(timestamp) ? timestamp : `${timestamp}Z`);
  return Number.isNaN(moment.getTime()) ? "" : formatDate(INDIA.format(moment));
}

/** "2026-04-22" shown as "22 Apr 2026". A calendar date, so no time zone applies. */
export function formatDate(value: unknown): string {
  const match = typeof value === "string" ? /^(\d{4})-(\d{2})-(\d{2})/.exec(value) : null;
  if (!match) return "";
  return `${Number(match[3])} ${MONTHS[Number(match[2]) - 1]} ${match[1]}`;
}

export function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

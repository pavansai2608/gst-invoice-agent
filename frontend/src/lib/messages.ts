/** The backend's check messages, worded for the screen. */
import { HEADER_FIELDS } from "./review";

const ID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;

export function plain(message: string): string {
  const named = message.replace(/^[a-z]+(_[a-z]+)*(?= (is|fails) )/, (name) => {
    return HEADER_FIELDS.find((field) => field.name === name)?.label ?? name;
  });
  return named.replace(new RegExp(`of invoice ${ID.source}`, "i"), "of another invoice");
}

/** The id of the other invoice a message mentions, so that it can be linked. */
export const otherInvoice = (message: string): string | null => ID.exec(message)?.[0] ?? null;

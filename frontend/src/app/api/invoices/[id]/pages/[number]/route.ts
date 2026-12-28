/** One page of the original document, as a picture. */
import { isUuid } from "@/lib/ids";
import { backend, errorFrom, relay } from "@/lib/server/backend";
import { failure, guard } from "@/lib/server/guard";

export async function GET(request: Request, context: { params: Promise<{ id: string; number: string }> }) {
  const denied = guard(request);
  if (denied) return denied;
  const { id, number } = await context.params;
  if (!isUuid(id) || !/^[1-9]\d?$/.test(number)) return failure(404, "Not found.");
  return relay(async () => {
    const response = await backend(`/invoices/${id}/pages/${number}`);
    if (!response.ok) return errorFrom(response);
    return new Response(response.body, {
      headers: {
        "Content-Type": response.headers.get("content-type") ?? "image/png",
        "Cache-Control": "private, max-age=3600",
        "X-Content-Type-Options": "nosniff",
      },
    });
  });
}

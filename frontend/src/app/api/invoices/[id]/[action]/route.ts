/** Approve, reject or read again. Nothing else is passed on to the backend. */
import { readLimited } from "@/lib/body";
import { isUuid } from "@/lib/ids";
import { backend, errorFrom, relay } from "@/lib/server/backend";
import { failure, guard } from "@/lib/server/guard";

const ACTIONS = new Set(["approve", "reject", "retry"]);
const MAX_BODY = 200_000;

export async function POST(request: Request, context: { params: Promise<{ id: string; action: string }> }) {
  const denied = guard(request);
  if (denied) return denied;
  const { id, action } = await context.params;
  if (!isUuid(id) || !ACTIONS.has(action)) return failure(404, "Not found.");
  const body = await readLimited(request, MAX_BODY);
  if (body === null) return failure(413, "Request is too large.");
  return relay(async () => {
    const response = await backend(
      `/invoices/${id}/${action}`,
      { method: "POST", headers: body ? { "Content-Type": "application/json" } : {}, body: body || undefined },
      action === "retry" ? 600 : 30,
    );
    const answer = await response.clone().json().catch(() => null);
    return answer?.id ? Response.json(answer, { status: response.status }) : errorFrom(response);
  });
}

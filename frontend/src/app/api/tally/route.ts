/** Download a Tally file. */
import { tallyQuery } from "@/lib/ids";
import { backend, errorFrom, relay } from "@/lib/server/backend";
import { failure, guard } from "@/lib/server/guard";

export async function GET(request: Request) {
  const denied = guard(request);
  if (denied) return denied;
  const params = new URL(request.url).searchParams;
  const part = params.get("part");
  if (part !== "masters" && part !== "vouchers") return failure(422, "Choose masters or vouchers.");
  return relay(async () => {
    const response = await backend(`/exports/tally?part=${part}${tallyQuery(params.get("from"), params.get("to"))}`, {}, 60);
    if (!response.ok) return errorFrom(response);
    return new Response(response.body, {
      headers: {
        "Content-Type": "application/xml",
        "Content-Disposition": `attachment; filename="tally-${part}.xml"`,
        "Cache-Control": "no-store",
      },
    });
  });
}

/** Upload a file. The body is passed on as it arrives; the backend checks its size and type. */
import { backend, errorFrom, relay } from "@/lib/server/backend";
import { config } from "@/lib/server/config";
import { failure, guard } from "@/lib/server/guard";

export async function POST(request: Request) {
  const denied = guard(request);
  if (denied) return denied;
  const type = request.headers.get("content-type") ?? "";
  if (!type.startsWith("multipart/form-data") || !request.body) return failure(415, "Send one PDF, PNG or JPEG file.");
  const { maxUploadMb } = config();
  const length = Number(request.headers.get("content-length"));
  if (length > maxUploadMb * 1024 * 1024 + 64 * 1024) return failure(413, `File is larger than ${maxUploadMb} MB.`);
  return relay(async () => {
    // Reading a scan and trying every model can take minutes.
    const response = await backend(
      "/invoices",
      { method: "POST", headers: { "Content-Type": type }, body: request.body, duplex: "half" },
      600,
    );
    // 502 with an invoice means the file is stored but no model could read it.
    const body = await response.clone().json().catch(() => null);
    return body?.id ? Response.json(body, { status: response.status }) : errorFrom(response);
  });
}

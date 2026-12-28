"use client";

import { LoaderCircle, Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { send } from "@/lib/client";
import type { Invoice } from "@/lib/types";

const TYPES = ["application/pdf", "image/png", "image/jpeg"];

export function AddInvoice({ maxUploadMb }: { maxUploadMb: number }) {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [reading, setReading] = useState("");

  async function upload(file: File) {
    if (!TYPES.includes(file.type)) return toast.error("Only PDF, PNG and JPEG files are accepted.");
    if (file.size > maxUploadMb * 1024 * 1024) return toast.error(`The file is larger than ${maxUploadMb} MB.`);
    const form = new FormData();
    form.append("file", file);
    setReading(file.name);
    const result = await send<Invoice>("/api/invoices", { method: "POST", body: form });
    setReading("");
    if (!result.ok) return toast.error(result.message);
    const { id, status } = result.data;
    if (status === "failed") {
      toast.error("No model could read this file. It is listed under “Could not be read”.");
      router.push("/");
    } else {
      if (status === "approved") toast.success("Approved automatically: every check passed.");
      if (status === "needs_review") toast.info("Sent to review. Please check the marked values.");
      if (status === "rejected") toast.info("This file was already processed and rejected.");
      router.push(`/invoices/${id}`);
    }
    router.refresh();
  }

  return (
    <>
      <input
        ref={input}
        type="file"
        aria-label="Invoice file"
        accept=".pdf,.png,.jpg,.jpeg"
        className="sr-only"
        tabIndex={-1}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) void upload(file);
        }}
      />
      <Button onClick={() => input.current?.click()} disabled={Boolean(reading)}>
        <Plus aria-hidden />
        Add invoice
      </Button>
      {reading ? (
        <p
          role="status"
          className="fixed inset-x-0 bottom-0 z-50 flex items-center justify-center gap-2 border-t bg-card px-4 py-3 shadow-md"
        >
          <LoaderCircle aria-hidden className="size-4 shrink-0 animate-spin" />
          <span className="min-w-0 break-all">Reading {reading}… A scan can take a few minutes.</span>
        </p>
      ) : null}
    </>
  );
}

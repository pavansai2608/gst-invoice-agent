"use client";

import { FileText, LoaderCircle, Plus, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { createContext, useContext, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { send } from "@/lib/client";
import type { Invoice } from "@/lib/types";
import { cn } from "cn";

const TYPES = ["application/pdf", "image/png", "image/jpeg"];
/** Made-up invoices in public/examples/, for visitors who have no bill at hand. */
const EXAMPLES = [
  "synthetic_example_1.pdf",
  "synthetic_example_2.pdf",
  "synthetic_example_3.pdf",
  "synthetic_example_4.jpg",
  "synthetic_example_5.jpg",
];

type Uploader = {
  reading: string;
  maxUploadMb: number;
  showExamples: boolean;
  choose: () => void;
  upload: (file: File) => void;
  tryExample: () => void;
};

const UploadContext = createContext<Uploader | null>(null);

function useUploader(): Uploader {
  const uploader = useContext(UploadContext);
  if (!uploader) throw new Error("UploadProvider is missing.");
  return uploader;
}

/** One file input and one "reading" bar for the header button, the drop area and the examples. */
export function UploadProvider({
  maxUploadMb,
  showExamples,
  children,
}: {
  maxUploadMb: number;
  showExamples: boolean;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const lastExample = useRef("");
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

  async function tryExample() {
    const others = EXAMPLES.filter((name) => name !== lastExample.current);
    const name = others[Math.floor(Math.random() * others.length)];
    lastExample.current = name;
    setReading(name);
    const response = await fetch(`/examples/${name}`).catch(() => null);
    if (!response?.ok) {
      setReading("");
      return toast.error("The example could not be loaded. Try again.");
    }
    const type = name.endsWith(".pdf") ? "application/pdf" : "image/jpeg";
    await upload(new File([await response.blob()], name, { type }));
  }

  return (
    <UploadContext.Provider
      value={{
        reading,
        maxUploadMb,
        showExamples,
        choose: () => input.current?.click(),
        upload: (file) => void upload(file),
        tryExample: () => void tryExample(),
      }}
    >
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
      {children}
      {reading ? (
        <p
          role="status"
          className="fixed inset-x-0 bottom-0 z-50 flex items-center justify-center gap-2 border-t bg-card px-4 py-3 shadow-md"
        >
          <LoaderCircle aria-hidden className="size-4 shrink-0 animate-spin" />
          <span className="min-w-0 break-all">Reading {reading}… A scan can take a few minutes.</span>
        </p>
      ) : null}
    </UploadContext.Provider>
  );
}

/** The header button, used on pages without the drop area. */
export function AddInvoice() {
  const { reading, choose } = useUploader();
  return (
    <Button onClick={choose} disabled={Boolean(reading)} className="bg-band font-semibold text-foreground hover:bg-band/85">
      <Plus aria-hidden />
      Add invoice
    </Button>
  );
}

export function DropZone() {
  const { reading, maxUploadMb, showExamples, choose, upload, tryExample } = useUploader();
  const [over, setOver] = useState(false);
  const busy = Boolean(reading);

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setOver(false);
        const file = event.dataTransfer.files[0];
        if (file && !busy) upload(file);
      }}
      className={cn(
        "rounded-2xl border-2 border-dashed border-foreground bg-card px-4 py-6 text-center",
        over && "border-solid bg-accent",
      )}
    >
      <p className="font-semibold">Drag a PDF or photo here</p>
      <p className="mt-0.5 text-sm text-muted-foreground">PDF, PNG or JPEG, up to {maxUploadMb} MB</p>
      <div className="mt-4 flex flex-wrap justify-center gap-2">
        <Button onClick={choose} disabled={busy} size="lg">
          <Upload aria-hidden />
          Choose file
        </Button>
        {showExamples ? (
          <Button onClick={tryExample} disabled={busy} size="lg" variant="outline" className="border-foreground">
            <FileText aria-hidden />
            Try an example invoice
          </Button>
        ) : null}
      </div>
      {showExamples ? (
        <p className="mt-3 text-sm text-muted-foreground">
          This is a public demo. Upload made-up invoices only: anyone can see them.
        </p>
      ) : null}
    </div>
  );
}

"use client";

import { RotateCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { send } from "@/lib/client";
import type { Invoice } from "@/lib/types";
import { cn } from "cn";

export function ReadAgain({ id }: { id: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  async function retry() {
    setBusy(true);
    const result = await send<Invoice>(`/api/invoices/${id}/retry`, { method: "POST" });
    setBusy(false);
    if (!result.ok) return toast.error(result.message);
    if (result.data.status === "failed") toast.error("It still cannot be read. Try again later.");
    else toast.success("Read. Check it now.");
    router.refresh();
  }

  return (
    <Button variant="outline" onClick={retry} disabled={busy} className="bg-card">
      <RotateCw aria-hidden className={cn(busy && "animate-spin")} />
      {busy ? "Reading…" : "Read again"}
    </Button>
  );
}

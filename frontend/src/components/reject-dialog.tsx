"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { sendJson } from "@/lib/client";
import { reasonError } from "@/lib/review";

export function RejectDialog({ id }: { id: string }) {
  const router = useRouter();
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function reject() {
    const invalid = reasonError(reason);
    if (invalid) return setError(invalid);
    setBusy(true);
    const result = await sendJson(`/api/invoices/${id}/reject`, { reason: reason.trim() });
    setBusy(false);
    if (!result.ok) return setError(result.message);
    toast.success("Rejected.");
    router.push("/");
    router.refresh();
  }

  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button type="button" variant="outline" className="text-destructive">
          Reject
        </Button>
      </DialogTrigger>
      <DialogContent className="overscroll-contain">
        <DialogHeader>
          <DialogTitle>Reject this invoice</DialogTitle>
          <DialogDescription>It stays in the records and is never sent to Tally or the sheet.</DialogDescription>
        </DialogHeader>
        <div className="space-y-1">
          <Label htmlFor="reason">Reason</Label>
          <Textarea
            id="reason"
            value={reason}
            maxLength={500}
            onChange={(event) => setReason(event.target.value)}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? "reason-note" : undefined}
          />
          {error ? (
            <p id="reason-note" role="alert" className="text-sm text-destructive">
              {error}
            </p>
          ) : null}
        </div>
        <DialogFooter>
          <Button onClick={reject} disabled={busy} className="bg-destructive text-white hover:bg-destructive/90">
            Reject invoice
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

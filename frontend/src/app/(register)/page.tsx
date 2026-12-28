import type { Metadata } from "next";

import { FailedList } from "@/components/failed-list";
import { InvoiceList } from "@/components/invoice-list";
import { read } from "@/lib/server/session";
import type { Invoice } from "@/lib/types";

export const metadata: Metadata = { title: "To review" };

export default async function ReviewQueue() {
  const [waiting, failed] = await Promise.all([
    read<Invoice[]>("/invoices?status=needs_review&limit=200"),
    read<Invoice[]>("/invoices?status=failed&limit=200"),
  ]);
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">To review</h1>
      {failed?.length ? <FailedList invoices={failed} /> : null}
      {waiting?.length ? (
        <InvoiceList invoices={waiting} showChecks />
      ) : (
        <div className="border bg-card px-4 py-12">
          <p className="font-medium">Nothing to review.</p>
          <p className="mt-1 text-muted-foreground">
            Add a bill with the button above, or wait for one to arrive by email.
          </p>
        </div>
      )}
    </div>
  );
}

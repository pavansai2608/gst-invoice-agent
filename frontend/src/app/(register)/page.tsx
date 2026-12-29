import type { Metadata } from "next";

import { DropZone } from "@/components/add-invoice";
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
    <>
      <div className="bg-band">
        <div className="page grid items-center gap-5 py-6 md:grid-cols-[1.1fr_0.9fr] md:gap-10 md:py-9">
          <div>
            <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight md:text-4xl">
              <span className="block">Drop a supplier bill.</span> See what needs a second look.
            </h1>
            <p className="mt-3 max-w-md">
              It reads the bill, tests the GST sums and flags only what you should check.
            </p>
          </div>
          <DropZone />
        </div>
      </div>
      <div className="page space-y-4 pt-6">
        <h2 className="text-xl font-semibold">To review</h2>
        {failed?.length ? <FailedList invoices={failed} /> : null}
        {waiting?.length ? (
          <InvoiceList invoices={waiting} showChecks />
        ) : (
          <div className="rounded-xl border bg-card px-4 py-10">
            <p className="font-medium">Nothing to review.</p>
            <p className="mt-1 text-muted-foreground">Add a bill above, or wait for one to arrive by email.</p>
          </div>
        )}
      </div>
    </>
  );
}

/** The original document beside its values. On phones the two are switched. */
"use client";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { DocumentPages } from "@/components/document-pages";
import { InvoiceForm } from "@/components/invoice-form";
import { ReadAgain } from "@/components/read-again";
import { StatusLabel } from "@/components/status";
import { Button } from "@/components/ui/button";
import { formatDay, text } from "@/lib/format";
import type { InvoiceDetail } from "@/lib/types";
import { cn } from "cn";

type View = "details" | "document";

export function InvoiceReview({ invoice, pages }: { invoice: InvoiceDetail; pages: number }) {
  const [view, setView] = useState<View>("details");
  const back = invoice.status === "approved" ? ["/approved", "Approved"] : ["/", "To review"];
  const last = invoice.history.at(-1);

  return (
    <div className="page space-y-4 pt-4">
      <div>
        <Link href={back[0]} className="inline-flex h-8 items-center gap-1 text-muted-foreground hover:text-foreground">
          <ChevronLeft aria-hidden className="size-4" />
          {back[1]}
        </Link>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="min-w-0 text-2xl font-semibold break-words">
            {text(invoice.extraction?.vendor_name) || invoice.filename}
          </h1>
          <StatusLabel status={invoice.status} />
        </div>
        <p className="text-sm break-all text-muted-foreground">{invoice.filename}</p>
      </div>

      <div className="flex gap-2 lg:hidden" role="group" aria-label="Show">
        {(["details", "document"] as const).map((name) => (
          <Button
            key={name}
            variant={view === name ? "default" : "outline"}
            aria-pressed={view === name}
            onClick={() => setView(name)}
            className="flex-1"
          >
            {name === "details" ? "Details" : "Document"}
          </Button>
        ))}
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,32rem)]">
        <div className={cn("lg:sticky lg:top-4 lg:block", view !== "document" && "hidden")}>
          <DocumentPages id={invoice.id} pages={pages} />
        </div>
        <div className={cn("min-w-0 space-y-4 lg:block", view !== "details" && "hidden")}>
          {invoice.status === "failed" ? (
            <div className="space-y-3 rounded-xl border border-destructive/40 bg-problem-bg p-4">
              <p>{invoice.error}</p>
              <ReadAgain id={invoice.id} />
            </div>
          ) : (
            <>
              {last ? (
                <p className="rounded-xl border bg-card px-4 py-3">
                  {last.action === "rejected" ? "Rejected" : "Approved"} by a person on {formatDay(last.created_at)}.
                  {last.reason ? ` Reason: ${last.reason}` : ""}
                </p>
              ) : null}
              <InvoiceForm invoice={invoice} />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

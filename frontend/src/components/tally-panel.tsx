/** Choose the invoice dates, then download the two files. */
import { Download } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { tallyQuery } from "@/lib/ids";
import type { TallySummary } from "@/lib/types";

type Props = { from: string; to: string; summary: TallySummary | null };

const STEPS = [
  { part: "masters", label: "Ledgers", note: "Import under Masters, and ignore ledgers that already exist." },
  { part: "vouchers", label: "Purchase vouchers", note: "Then import under Transactions." },
];

export function TallyPanel({ from, to, summary }: Props) {
  return (
    <section aria-labelledby="tally" className="overflow-hidden rounded-xl border bg-card">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b px-4 py-4">
        <div>
          <h2 id="tally" className="text-lg font-semibold">Download for Tally</h2>
          <p role="status" className="text-muted-foreground">
            {summary
              ? `${summary.included} ${summary.included === 1 ? "invoice" : "invoices"} will be in the files.`
              : "The start date is after the end date."}
          </p>
        </div>
        {/* A plain form, so the dates stay in the address and can be bookmarked. */}
        <form action="/approved" className="flex flex-wrap items-end gap-2">
          <div className="space-y-1">
            <Label htmlFor="from">Invoice date from</Label>
            <Input id="from" name="from" type="date" defaultValue={from} key={`from-${from}`} />
          </div>
          <div className="space-y-1">
            <Label htmlFor="to">to</Label>
            <Input id="to" name="to" type="date" defaultValue={to} key={`to-${to}`} />
          </div>
          <Button type="submit" variant="outline">Show</Button>
        </form>
      </div>
      {summary?.included ? (
        <ol className="divide-y">
          {STEPS.map((step, index) => (
            <li key={step.part} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
              <p>
                <span className="font-medium">
                  {index + 1}. {step.label}
                </span>
                <span className="block text-sm text-muted-foreground">{step.note}</span>
              </p>
              <Button asChild variant={index ? "default" : "outline"}>
                <a href={`/api/tally?part=${step.part}${tallyQuery(from, to)}`} download>
                  <Download aria-hidden />
                  Download {step.label.toLowerCase()}
                </a>
              </Button>
            </li>
          ))}
        </ol>
      ) : null}
      <p className="border-t px-4 py-3 text-sm text-muted-foreground">
        Back up the Tally company first. In TallyPrime, press Alt+O to import.
      </p>
      {summary?.skipped.length ? (
        <div className="border-t bg-check-bg px-4 py-3">
          <h3 className="font-medium text-check">Left out of the files ({summary.skipped.length})</h3>
          <ul className="mt-1 space-y-1 text-sm">
            {summary.skipped.map((item) => (
              <li key={item.invoice_id}>
                <Link href={`/invoices/${item.invoice_id}`} className="break-all underline underline-offset-4">
                  {item.filename}
                </Link>
                : {item.reason}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

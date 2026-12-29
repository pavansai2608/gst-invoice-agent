/** One strip per bill: a table on wide screens, cards on phones. */
import Link from "next/link";

import { formatAmount, formatDate, text } from "@/lib/format";
import { plain } from "@/lib/messages";
import type { Invoice } from "@/lib/types";
import { cn } from "cn";

const vendor = (invoice: Invoice) => text(invoice.extraction?.vendor_name) || invoice.filename;
const rupees = (invoice: Invoice) => {
  const amount = formatAmount(invoice.extraction?.total);
  return amount ? `₹ ${amount}` : "";
};

function toCheck(invoice: Invoice): string {
  const [first, ...rest] = invoice.issues ?? [];
  if (!first) return invoice.issues ? "Confirm the marked values" : "Check every value";
  const words = plain(first.message);
  return rest.length ? `${words} (and ${rest.length} more)` : words;
}

function Reason({ invoice }: { invoice: Invoice }) {
  const duplicate = invoice.issues?.some((issue) => issue.code.includes("duplicate"));
  return (
    <span
      className={cn(
        "inline-block rounded-md px-2.5 py-1 text-sm font-medium",
        duplicate ? "bg-problem-bg text-destructive" : "bg-check-bg text-check",
      )}
    >
      {toCheck(invoice)}
    </span>
  );
}

/** A drawing of a sheet of paper. Decoration only. */
function Sheet() {
  return (
    <span
      aria-hidden
      className="h-12 w-9 shrink-0 rounded-sm border bg-[repeating-linear-gradient(var(--card)_0_6px,var(--border)_6px_7px)]"
    />
  );
}

const CELL = "border-y bg-card px-4 py-3 group-hover:bg-accent first:rounded-l-xl first:border-l last:rounded-r-xl last:border-r";

export function InvoiceList({ invoices, showChecks = false }: { invoices: Invoice[]; showChecks?: boolean }) {
  return (
    <>
      <table className="-my-2.5 hidden w-full border-separate border-spacing-y-2.5 text-left md:table">
        <thead className="sr-only">
          <tr>
            <th scope="col">Vendor, invoice number and date</th>
            {showChecks ? <th scope="col">What to check</th> : null}
            <th scope="col">Total</th>
            <th scope="col">Open</th>
          </tr>
        </thead>
        <tbody>
          {invoices.map((invoice) => (
            <tr key={invoice.id} className="group relative">
              <td className={CELL}>
                <div className="flex items-center gap-4">
                  <Sheet />
                  <div className="min-w-0">
                    {/* The link covers the whole row. */}
                    <Link href={`/invoices/${invoice.id}`} className="font-semibold after:absolute after:inset-0">
                      <span className="break-words">{vendor(invoice)}</span>
                    </Link>
                    <p className="text-sm text-muted-foreground">
                      {[text(invoice.extraction?.invoice_number), formatDate(invoice.extraction?.invoice_date)]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  </div>
                </div>
              </td>
              {showChecks ? (
                <td className={cn(CELL, "max-w-sm")}>
                  <Reason invoice={invoice} />
                </td>
              ) : null}
              <td className={cn(CELL, "text-right font-semibold whitespace-nowrap")}>{rupees(invoice)}</td>
              <td className={cn(CELL, "w-28 text-right")}>
                <span aria-hidden className="inline-block rounded-lg border border-foreground px-3 py-1.5 text-sm font-medium">
                  {showChecks ? "Review" : "View"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="space-y-2.5 md:hidden">
        {invoices.map((invoice) => (
          <li key={invoice.id}>
            <Link href={`/invoices/${invoice.id}`} className="block rounded-xl border bg-card px-4 py-3 active:bg-accent">
              <span className="flex justify-between gap-3">
                <span className="min-w-0 font-semibold break-words">{vendor(invoice)}</span>
                <span className="shrink-0 font-semibold">{rupees(invoice)}</span>
              </span>
              <span className="flex justify-between gap-3 text-sm text-muted-foreground">
                <span className="min-w-0 break-all">{text(invoice.extraction?.invoice_number)}</span>
                <span className="shrink-0">{formatDate(invoice.extraction?.invoice_date)}</span>
              </span>
              {showChecks ? (
                <span className="mt-2 block">
                  <Reason invoice={invoice} />
                </span>
              ) : null}
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}

/** A ruled table on wide screens, a ruled list on phones. */
import Link from "next/link";

import { formatAmount, formatDate, text } from "@/lib/format";
import { plain } from "@/lib/messages";
import type { Invoice } from "@/lib/types";

const vendor = (invoice: Invoice) => text(invoice.extraction?.vendor_name) || invoice.filename;

function toCheck(invoice: Invoice): string {
  const [first, ...rest] = invoice.issues ?? [];
  if (!first) return invoice.issues ? "Confirm the marked values" : "Check every value";
  const words = plain(first.message);
  return rest.length ? `${words} (and ${rest.length} more)` : words;
}

export function InvoiceList({ invoices, showChecks = false }: { invoices: Invoice[]; showChecks?: boolean }) {
  return (
    <div className="border bg-card">
      <table className="hidden w-full text-left md:table">
        <thead className="border-b-2 border-foreground text-[0.8125rem] text-muted-foreground">
          <tr>
            <th scope="col" className="px-4 py-2 font-medium">Vendor</th>
            <th scope="col" className="px-4 py-2 font-medium">Invoice number</th>
            <th scope="col" className="px-4 py-2 font-medium">Date</th>
            <th scope="col" className="px-4 py-2 text-right font-medium">Total (₹)</th>
            {showChecks ? <th scope="col" className="px-4 py-2 font-medium">What to check</th> : null}
          </tr>
        </thead>
        <tbody className="divide-y">
          {invoices.map((invoice) => (
            <tr key={invoice.id} className="relative h-12 hover:bg-accent">
              <td className="max-w-64 px-4 py-2">
                {/* The link covers the whole row. */}
                <Link href={`/invoices/${invoice.id}`} className="font-medium text-primary after:absolute after:inset-0">
                  <span className="break-words">{vendor(invoice)}</span>
                </Link>
              </td>
              <td className="px-4 py-2 whitespace-nowrap">{text(invoice.extraction?.invoice_number)}</td>
              <td className="px-4 py-2 whitespace-nowrap">{formatDate(invoice.extraction?.invoice_date)}</td>
              <td className="px-4 py-2 text-right">{formatAmount(invoice.extraction?.total)}</td>
              {showChecks ? <td className="max-w-md px-4 py-2 text-check">{toCheck(invoice)}</td> : null}
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="divide-y md:hidden">
        {invoices.map((invoice) => (
          <li key={invoice.id}>
            <Link href={`/invoices/${invoice.id}`} className="block px-4 py-3 active:bg-accent">
              <span className="flex justify-between gap-3">
                <span className="min-w-0 font-medium break-words text-primary">{vendor(invoice)}</span>
                <span className="shrink-0 font-medium">{formatAmount(invoice.extraction?.total)}</span>
              </span>
              <span className="flex justify-between gap-3 text-sm text-muted-foreground">
                <span className="min-w-0 break-all">{text(invoice.extraction?.invoice_number)}</span>
                <span className="shrink-0">{formatDate(invoice.extraction?.invoice_date)}</span>
              </span>
              {showChecks ? <span className="mt-1 block text-sm text-check">{toCheck(invoice)}</span> : null}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

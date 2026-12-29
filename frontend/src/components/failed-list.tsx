/** Without this, an emailed invoice that no model could read would go unnoticed. */
import Link from "next/link";

import { ReadAgain } from "@/components/read-again";
import type { Invoice } from "@/lib/types";

export function FailedList({ invoices }: { invoices: Invoice[] }) {
  return (
    <section aria-labelledby="unread" className="rounded-xl border border-destructive/40 bg-problem-bg">
      <h2 id="unread" className="px-4 pt-3 font-semibold text-destructive">
        Could not be read ({invoices.length})
      </h2>
      <ul className="divide-y divide-destructive/20">
        {invoices.map((invoice) => (
          <li key={invoice.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <div className="min-w-0">
              <Link href={`/invoices/${invoice.id}`} className="font-medium break-all underline underline-offset-4">
                {invoice.filename}
              </Link>
              <p className="text-sm">{invoice.error}</p>
            </div>
            <ReadAgain id={invoice.id} />
          </li>
        ))}
      </ul>
    </section>
  );
}

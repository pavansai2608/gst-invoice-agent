import type { Metadata } from "next";

import { InvoiceList } from "@/components/invoice-list";
import { TallyPanel } from "@/components/tally-panel";
import { isDate, tallyQuery } from "@/lib/ids";
import { read } from "@/lib/server/session";
import type { Invoice, TallySummary } from "@/lib/types";

export const metadata: Metadata = { title: "Approved" };

const LIMIT = 200;

type Search = { from?: string; to?: string };

export default async function Approved({ searchParams }: { searchParams: Promise<Search> }) {
  const search = await searchParams;
  const from = isDate(search.from) ? search.from : "";
  const to = isDate(search.to) ? search.to : "";
  const [invoices, summary] = await Promise.all([
    read<Invoice[]>(`/invoices?status=approved&limit=${LIMIT}`),
    read<TallySummary>(`/exports/tally/summary?${tallyQuery(from, to).slice(1)}`),
  ]);
  // ISO dates compare correctly as text.
  const shown = (invoices ?? []).filter((invoice) => {
    const day = invoice.extraction?.invoice_date;
    if (!from && !to) return true;
    return typeof day === "string" && (!from || day >= from) && (!to || day <= to);
  });
  return (
    <div className="page space-y-5 pt-6">
      <h1 className="text-2xl font-semibold">Approved</h1>
      <TallyPanel from={from} to={to} summary={summary} />
      {shown.length ? (
        <InvoiceList invoices={shown} />
      ) : (
        <p className="rounded-xl border bg-card px-4 py-12 text-muted-foreground">
          {from || to ? "No approved invoice has a date in this range." : "No invoice has been approved yet."}
        </p>
      )}
      {invoices?.length === LIMIT ? (
        <p className="text-sm text-muted-foreground">
          The list shows the latest {LIMIT} approved invoices. The Tally files include all of them.
        </p>
      ) : null}
    </div>
  );
}

import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { InvoiceReview } from "@/components/invoice-review";
import { isUuid } from "@/lib/ids";
import { read } from "@/lib/server/session";
import type { InvoiceDetail } from "@/lib/types";

export const metadata: Metadata = { title: "Invoice" };

export default async function InvoicePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const invoice = await read<InvoiceDetail>(`/invoices/${id}`);
  if (!invoice) notFound();
  const document = await read<{ pages: number }>(`/invoices/${id}/pages`);
  // The key starts the form again after the file has been read again.
  return <InvoiceReview key={`${invoice.id}-${invoice.status}`} invoice={invoice} pages={document?.pages ?? 0} />;
}

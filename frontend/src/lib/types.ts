/** What the backend returns. See backend/api/schemas.py. */
export type Status = "approved" | "needs_review" | "rejected" | "failed";

export type Line = Record<string, string | null>;

export type Extraction = { line_items?: Line[] } & { [field: string]: string | Line[] | null | undefined };

export type Issue = { field: string; code: string; message: string };

export type ReviewEvent = { action: string; reason: string | null; created_at: string };

export type Invoice = {
  id: string;
  filename: string;
  status: Status;
  extraction: Extraction | null;
  issues: Issue[] | null;
  confidence: Record<string, number> | null;
  error: string | null;
  created_at: string;
};

export type InvoiceDetail = Invoice & { history: ReviewEvent[] };

export type TallySummary = {
  included: number;
  skipped: { invoice_id: string; filename: string; reason: string }[];
};

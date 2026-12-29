"use client";

import { Check, Plus, Trash2, TriangleAlert, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { RejectDialog } from "@/components/reject-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { sendJson } from "@/lib/client";
import { otherInvoice, plain } from "@/lib/messages";
import {
  AMOUNT_FIELDS,
  BILL_FIELDS,
  type Field,
  formErrors,
  LINE_FIELDS,
  LOW_CONFIDENCE,
  reasonError,
  SUPPLIER_FIELDS,
  toForm,
  toRequestData,
} from "@/lib/review";
import type { InvoiceDetail, Issue } from "@/lib/types";
import { cn } from "cn";

export function InvoiceForm({ invoice }: { invoice: InvoiceDetail }) {
  const router = useRouter();
  const [form, setForm] = useState(() => toForm(invoice.extraction));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [issues, setIssues] = useState<Issue[]>(invoice.issues ?? []);
  const [problem, setProblem] = useState("");
  const [override, setOverride] = useState("");
  const [busy, setBusy] = useState(false);
  const open = invoice.status === "needs_review";
  const [changed, setChanged] = useState(false);

  // Ask before a reload or a closed tab throws typed corrections away.
  useEffect(() => {
    if (!changed) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [changed]);

  const setHeader = (name: string, value: string) =>
    setForm((now) => ({ ...now, header: { ...now.header, [name]: value } }));
  const setLine = (key: number, name: string, value: string) =>
    setForm((now) => ({
      ...now,
      lines: now.lines.map((row) => (row.key === key ? { ...row, values: { ...row.values, [name]: value } } : row)),
    }));
  const addLine = () =>
    setForm((now) => ({
      ...now,
      lines: [...now.lines, { key: Math.max(-1, ...now.lines.map((row) => row.key)) + 1, values: {} }],
    }));
  const removeLine = (key: number) =>
    setForm((now) => ({ ...now, lines: now.lines.filter((row) => row.key !== key) }));

  async function approve(event: React.FormEvent) {
    event.preventDefault();
    const found = formErrors(form);
    const reason = override.trim();
    if (reason && reasonError(reason)) found.override = reasonError(reason)!;
    setErrors(found);
    setProblem("");
    const [first] = Object.keys(found);
    if (first) return document.getElementById(first)?.focus();
    setBusy(true);
    const result = await sendJson(`/api/invoices/${invoice.id}/approve`, {
      data: toRequestData(form),
      override_reason: reason || null,
    });
    setBusy(false);
    if (!result.ok) {
      setProblem(result.message);
      if (result.issues.length) setIssues(result.issues);
      return;
    }
    toast.success("Approved.");
    router.push("/");
    router.refresh();
  }

  function input(id: string, field: Field, value: string, onChange: (value: string) => void, flagged: boolean) {
    const message = errors[id];
    return (
      <Input
        id={id}
        name={id}
        autoComplete="off"
        spellCheck={field.name === "description"}
        type={field.kind === "date" ? "date" : "text"}
        inputMode={field.kind === "amount" ? "decimal" : undefined}
        value={value}
        readOnly={!open}
        maxLength={field.name === "description" ? 500 : 100}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={Boolean(message)}
        aria-describedby={message || flagged ? `${id}-note` : undefined}
        className={cn(
          field.kind === "amount" && "text-right",
          flagged && "border-check bg-check-bg",
          !open && "border-border bg-muted",
        )}
      />
    );
  }

  /** What a person should know about one header value. */
  function note(name: string): { flagged: boolean; words: string } {
    if (!open) return { flagged: false, words: "" };
    const issue = issues.find((item) => item.field === name);
    const doubtful = (invoice.confidence?.[name] ?? 1) < LOW_CONFIDENCE;
    return { flagged: Boolean(issue) || doubtful, words: issue ? plain(issue.message) : doubtful ? "Check this" : "" };
  }

  function underField(name: string, words: string) {
    const message = errors[name];
    return message || words ? (
      <p id={`${name}-note`} className={cn("text-sm", message ? "text-destructive" : "text-check")}>
        {message ?? words}
      </p>
    ) : null;
  }

  function group(title: string, fields: Field[]) {
    return (
      <fieldset className="rounded-xl border bg-card p-4">
        <legend className="sr-only">{title}</legend>
        <h2 aria-hidden className="mb-3 text-lg font-semibold">{title}</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          {fields.map((field) => {
            const { flagged, words } = note(field.name);
            return (
              <div key={field.name} className={cn("space-y-1", field.name === "vendor_name" && "sm:col-span-2")}>
                <Label htmlFor={field.name}>{field.label}</Label>
                {input(field.name, field, form.header[field.name], (value) => setHeader(field.name, value), flagged)}
                {underField(field.name, words)}
              </div>
            );
          })}
        </div>
      </fieldset>
    );
  }

  return (
    <form onSubmit={approve} onChange={() => setChanged(true)} noValidate className="space-y-4">
      {open ? (
        <div className="rounded-xl border border-check/40 bg-check-bg px-4 py-3">
          <h2 className="flex items-center gap-2 font-semibold text-check">
            <TriangleAlert aria-hidden className="size-4" />
            {issues.length ? "Fix or confirm these" : invoice.issues ? "All checks pass" : "Not checked yet"}
          </h2>
          {issues.length ? (
            <ul className="mt-1 list-disc pl-5">
              {issues.map((issue) => (
                <li key={`${issue.field}-${issue.code}-${issue.message}`}>
                  {plain(issue.message)}
                  {otherInvoice(issue.message) ? (
                    <>
                      {" "}
                      <Link href={`/invoices/${otherInvoice(issue.message)}`} className="underline underline-offset-4">
                        Open it
                      </Link>
                    </>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : (
            <p>
              {invoice.issues ? "Confirm the marked values against the document." : "Compare every value with the document."}
            </p>
          )}
        </div>
      ) : null}

      {group("Supplier", SUPPLIER_FIELDS)}
      {group("Invoice", BILL_FIELDS)}

      {/* Set out as in a ledger: figures on the right and a double rule under the total. */}
      <fieldset className="rounded-xl border bg-card p-4">
        <legend className="sr-only">Amounts</legend>
        <h2 aria-hidden className="mb-2 text-lg font-semibold">Amounts (₹)</h2>
        {AMOUNT_FIELDS.map((field) => {
          const { flagged, words } = note(field.name);
          const isTotal = field.name === "total";
          return (
            <div
              key={field.name}
              className={cn("py-1", isTotal && "mt-1 border-t border-b-4 border-foreground py-2 [border-bottom-style:double]")}
            >
              <div className="grid grid-cols-[1fr_minmax(0,11rem)] items-center gap-3">
                <Label htmlFor={field.name} className={cn(isTotal && "text-base font-semibold")}>
                  {field.label}
                </Label>
                {input(field.name, field, form.header[field.name], (value) => setHeader(field.name, value), flagged)}
              </div>
              <div className="text-right">{underField(field.name, words)}</div>
            </div>
          );
        })}
      </fieldset>

      <fieldset className="rounded-xl border bg-card p-4">
        <legend className="sr-only">Line items</legend>
        <h2 aria-hidden className="text-lg font-semibold">Line items</h2>
        {form.lines.length ? null : <p className="mt-2 text-muted-foreground">No line was read.</p>}
        <ol className="divide-y">
          {form.lines.map((row, index) => (
            <li key={row.key} className="grid grid-cols-2 gap-2 py-3 sm:grid-cols-6">
              {LINE_FIELDS.map((field) => {
                const id = `${row.key}.${field.name}`;
                return (
                  <div
                    key={field.name}
                    className={cn("space-y-1 sm:col-span-2", field.name === "description" && "col-span-2 sm:col-span-6")}
                  >
                    <Label htmlFor={id} className="text-[0.8125rem] text-muted-foreground">
                      {field.label}
                      <span className="sr-only">, line {index + 1}</span>
                    </Label>
                    {input(id, field, row.values[field.name] ?? "", (value) => setLine(row.key, field.name, value), false)}
                    {underField(id, "")}
                  </div>
                );
              })}
              {open ? (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => removeLine(row.key)}
                  className="col-span-2 justify-self-end text-muted-foreground sm:col-span-6"
                >
                  <Trash2 aria-hidden />
                  Remove line {index + 1}
                </Button>
              ) : null}
            </li>
          ))}
        </ol>
        {open ? (
          <Button type="button" variant="outline" onClick={addLine}>
            <Plus aria-hidden />
            Add a line
          </Button>
        ) : null}
      </fieldset>

      {open && issues.length ? (
        <div className="space-y-1 rounded-xl border bg-card p-4">
          <Label htmlFor="override">Override reason (only if a check still fails)</Label>
          <Input
            id="override"
            value={override}
            maxLength={500}
            onChange={(event) => setOverride(event.target.value)}
            aria-invalid={Boolean(errors.override)}
            aria-describedby={errors.override ? "override-note" : undefined}
          />
          {underField("override", "")}
        </div>
      ) : null}

      {open ? (
        <div className="sticky bottom-0 -mx-4 border-t bg-card px-4 py-3 shadow-[0_-2px_8px_rgb(0_0_0/0.06)] lg:mx-0 lg:rounded-xl lg:border lg:shadow-none">
          {problem ? (
            <p role="alert" className="mb-2 flex items-start gap-2 text-destructive">
              <X aria-hidden className="mt-1 size-4 shrink-0" />
              {problem}
            </p>
          ) : null}
          <div className="flex justify-between gap-3">
            <RejectDialog id={invoice.id} />
            <Button type="submit" disabled={busy} className="flex-1 sm:flex-none sm:px-8">
              <Check aria-hidden />
              {busy ? "Approving…" : "Approve"}
            </Button>
          </div>
        </div>
      ) : null}
    </form>
  );
}

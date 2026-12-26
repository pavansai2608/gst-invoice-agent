"""Review screen: original document on the left, editable fields on the right."""

import sys
from pathlib import Path

import pypdfium2
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from review_app import client  # noqa: E402

HEADER_FIELDS = (
    "supplier_gstin", "vendor_name", "buyer_gstin", "invoice_number", "invoice_date",
    "place_of_supply", "taxable_value", "cgst", "sgst", "igst", "cess", "round_off", "total",
)  # fmt: skip
LINE_FIELDS = ("description", "hsn_sac", "quantity", "unit_price", "taxable_value", "tax_rate")
LOW_CONFIDENCE = 0.8


def show_document(invoice: dict) -> None:
    content = client.original_file(invoice["id"])
    if content.startswith(b"%PDF-"):
        for page in pypdfium2.PdfDocument(content):
            st.image(page.render(scale=1.6).to_pil())
    else:
        st.image(content)


def edit_fields(invoice: dict) -> dict:
    extraction = invoice["extraction"] or {}
    confidence = invoice["confidence"] or {}
    values = {}
    for field in HEADER_FIELDS:
        label = field.replace("_", " ")
        if confidence.get(field, 1) < LOW_CONFIDENCE:
            label = f"⚠️ {label} (check this)"
        typed = st.text_input(
            label, value=extraction.get(field) or "", key=f"{invoice['id']}{field}"
        )
        values[field] = typed.strip() or None

    st.caption("Line items")
    rows = [
        {name: line.get(name) or "" for name in LINE_FIELDS}
        for line in extraction.get("line_items", [])
    ]
    edited = st.data_editor(
        rows or [dict.fromkeys(LINE_FIELDS, "")],
        num_rows="dynamic",
        key=f"{invoice['id']}lines",
    )
    values["line_items"] = [
        {name: str(row.get(name) or "").strip() or None for name in LINE_FIELDS}
        for row in edited
        if any(str(row.get(name) or "").strip() for name in LINE_FIELDS)
    ]
    return values


def act(action, *arguments) -> None:
    try:
        action(*arguments)
    except client.BackendError as error:
        st.error(str(error))
        for issue in error.issues:
            st.warning(issue["message"])
        return
    st.session_state["done"] = "Saved."
    st.rerun()


def main() -> None:
    st.set_page_config(page_title="Invoice review", layout="wide")
    st.title("Invoice review")
    if message := st.session_state.pop("done", None):
        st.success(message)
    try:
        invoices = client.flagged()
    except client.BackendError as error:
        st.error(str(error))
        return
    if not invoices:
        st.info("Nothing to review.")
        return

    by_id = {invoice["id"]: invoice for invoice in invoices}
    chosen = st.selectbox(
        f"{len(invoices)} waiting",
        list(by_id),
        format_func=lambda i: f"{by_id[i]['filename']} ({i[:8]})",
    )
    invoice = by_id[chosen]

    document_column, form_column = st.columns(2)
    with document_column:
        show_document(invoice)
    with form_column:
        for issue in invoice["issues"] or []:
            st.warning(issue["message"])
        if not invoice["issues"]:
            st.info("All checks pass. Please confirm the marked values against the document.")
        values = edit_fields(invoice)
        override = st.text_input("Override reason (only if a check still fails)")
        if st.button("Approve", type="primary"):
            act(client.approve, chosen, values, override.strip() or None)
        reason = st.text_input("Reason for rejecting")
        if st.button("Reject"):
            if reason.strip():
                act(client.reject, chosen, reason.strip())
            else:
                st.error("Give a reason to reject.")


main()

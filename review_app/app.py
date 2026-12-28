"""Review screen: original document on the left, editable fields on the right."""

import os
import secrets
import sys
import time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from review_app import client  # noqa: E402
from review_app.rendering import pdf_pages  # noqa: E402

HEADER_FIELDS = (
    "supplier_gstin", "vendor_name", "buyer_gstin", "invoice_number", "invoice_date",
    "place_of_supply", "taxable_value", "cgst", "sgst", "igst", "cess", "round_off", "total",
)  # fmt: skip
LINE_FIELDS = ("description", "hsn_sac", "quantity", "unit_price", "taxable_value", "tax_rate")
LOW_CONFIDENCE = 0.8
UPLOAD_RESULTS = {
    "approved": "Approved automatically: every check passed.",
    "needs_review": "Sent to review. It is in the list below.",
    "rejected": "This file was already processed and rejected.",
}


def signed_in() -> bool:
    """Ask for REVIEW_PASSWORD if one is set. Without one, the screen must stay on this computer."""
    expected = os.environ.get("REVIEW_PASSWORD", "")
    if not expected or st.session_state.get("signed_in"):
        return True
    with st.form("sign_in"):
        typed = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            if secrets.compare_digest(typed.encode(), expected.encode()):
                st.session_state["signed_in"] = True
                st.rerun()
            time.sleep(1)  # slows down guessing
            st.error("Wrong password.")
    return False


def upload_form() -> None:
    with st.expander("Add an invoice"), st.form("upload", clear_on_submit=True):
        file = st.file_uploader("PDF, PNG or JPEG", type=["pdf", "png", "jpg", "jpeg"])
        if not st.form_submit_button("Read it") or file is None:
            return
        try:
            with st.spinner("Reading. A scan can take a few minutes."):
                invoice = client.upload(file.name, file.getvalue())
        except client.BackendError as error:
            st.error(str(error))
            return
        st.info(UPLOAD_RESULTS.get(invoice["status"], invoice["status"]))
        st.json(invoice["extraction"] or {}, expanded=False)


@st.cache_data(max_entries=5, show_spinner=False)
def document_images(invoice_id: str) -> list:
    """Kept for a while, because the whole script runs again after every edit."""
    content = client.original_file(invoice_id)
    return pdf_pages(content) if content.startswith(b"%PDF-") else [content]


def show_document(invoice: dict) -> None:
    try:
        images = document_images(invoice["id"])
    except client.BackendError as error:
        st.error(f"Cannot show the document. {error}")
        return
    for image in images:
        st.image(image)


def show_failed(invoices: list[dict]) -> None:
    """Without this, an emailed invoice that no model could read would go unnoticed."""
    if not invoices:
        return
    with st.expander(f"⚠️ {len(invoices)} could not be read", expanded=True):
        for invoice in invoices:
            # Plain text: the sender chose the file name, so it must not be able to add links.
            st.text(f"{invoice['filename']} ({invoice['id'][:8]}): {invoice['error']}")
            if st.button("Read again", key=f"retry{invoice['id']}"):
                with st.spinner("Reading..."):
                    act(client.retry, invoice["id"])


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
    if not signed_in():
        return
    if message := st.session_state.pop("done", None):
        st.success(message)
    upload_form()
    try:
        invoices, unread = client.flagged(), client.failed()
    except client.BackendError as error:
        st.error(str(error))
        return
    show_failed(unread)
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

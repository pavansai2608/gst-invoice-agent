"""Page layouts for synthetic invoices, and which layouts and vendors each data split may use.

Training, validation and test never share a layout or a vendor, so a test score cannot come from
memorising a template.
"""

from dataclasses import dataclass

_COLUMNS = ("description", "hsn_sac", "quantity", "unit_price", "taxable_value", "tax_rate")
_HEADINGS = ("Description", "HSN", "Qty", "Rate", "Taxable", "GST %")


@dataclass(frozen=True)
class Layout:
    font: str = "Helvetica"
    bold: str = "Helvetica-Bold"
    title: str = "TAX INVOICE"
    title_x: int = 40
    number_label: str = "Invoice No"
    date_label: str = "Invoice Date"
    buyer_label: str = "Buyer GSTIN"
    place_label: str = "Place of Supply"
    date_format: str = "%d-%m-%Y"
    columns: tuple[str, ...] = _COLUMNS
    headings: tuple[str, ...] = _HEADINGS
    totals_x: int = 340
    total_label: str = "Total amount"
    meta_on_right: bool = False
    group_digits: bool = False  # 1,23,456.00 instead of 123456.00
    percent_sign: bool = False
    place_format: str = "{name}"


def _order(*keys: str) -> dict:
    return {"columns": keys, "headings": tuple(_HEADINGS[_COLUMNS.index(k)] for k in keys)}


_TIMES = {"font": "Times-Roman", "bold": "Times-Bold"}
_COURIER = {"font": "Courier", "bold": "Courier-Bold"}

LAYOUTS = (
    # 0-5: training
    Layout(),
    Layout(**_TIMES, title_x=255, date_format="%d/%m/%Y"),
    Layout(**_COURIER, title_x=425, date_format="%d %b %Y", totals_x=40),
    Layout(title="GST INVOICE", number_label="Bill No", date_label="Bill Date",
           meta_on_right=True, group_digits=True),
    Layout(**_TIMES, title="INVOICE", number_label="Invoice #", percent_sign=True,
           place_format="{code}-{name}",
           **_order("description", "quantity", "unit_price", "hsn_sac", "tax_rate",
                    "taxable_value")),
    Layout(title_x=255, buyer_label="Customer GSTIN", total_label="Grand Total",
           date_format="%d.%m.%Y", group_digits=True, totals_x=40),
    # 6-7: validation
    Layout(**_TIMES, title="Tax Invoice", number_label="Document No", date_label="Dated",
           date_format="%d-%b-%Y", meta_on_right=True, total_label="Amount Payable",
           **_order("hsn_sac", "description", "quantity", "unit_price", "tax_rate",
                    "taxable_value")),
    Layout(**_COURIER, title="SALES INVOICE", buyer_label="Recipient GSTIN",
           place_format="{name} ({code})", percent_sign=True, group_digits=True),
    # 8-11: test
    Layout(title="TAX INVOICE (Original)", title_x=200, number_label="Inv. No",
           date_label="Inv. Date", buyer_label="GSTIN of Recipient", group_digits=True,
           total_label="Invoice Value", place_format="{code} - {name}"),
    Layout(**_TIMES, title="GST BILL", number_label="Bill Number", date_label="Date of Issue",
           buyer_label="Billed To GSTIN", date_format="%d %B %Y", totals_x=40,
           percent_sign=True,
           **_order("description", "hsn_sac", "unit_price", "quantity", "taxable_value",
                    "tax_rate")),
    Layout(**_COURIER, title="INVOICE CUM CHALLAN", title_x=220, number_label="Voucher No",
           date_label="Voucher Date", meta_on_right=False, date_format="%d/%m/%y",
           total_label="Net Payable"),
    Layout(title="Supply Invoice", title_x=420, number_label="Reference", date_label="Raised On",
           buyer_label="Client GSTIN", place_label="Supply State", meta_on_right=True,
           group_digits=True, total_label="Total Due",
           **_order("tax_rate", "description", "hsn_sac", "quantity", "unit_price",
                    "taxable_value")),
)  # fmt: skip

SPLIT_LAYOUTS = {"train": range(0, 6), "validation": range(6, 8), "test": range(8, 12)}

SPLIT_VENDORS = {
    "train": (
        "Asha Stationery Mart", "Vindhya Hardware Traders", "Coromandel Packaging",
        "Nilgiri Office Systems", "Sahyadri Electricals", "Godavari Foods Supply",
        "Deccan Print Works", "Malabar Textiles Depot", "Aravali Safety Gear",
        "Kaveri Cleaning Supplies", "Satpura Furniture House", "Ganga Paper Traders",
    ),
    "validation": (
        "Konark Tools and Dies", "Narmada Lab Supplies", "Pallavan Auto Spares",
        "Chenab Cold Storage", "Teesta Network Solutions", "Mandovi Glass Works",
    ),
    "test": (
        "Himalaya Scientific Co", "Sabarmati Fasteners", "Brahmaputra Agro Inputs",
        "Periyar Plastic Industries", "Zanskar Outdoor Equipment", "Musi Electrical Stores",
        "Tungabhadra Pipes and Fittings", "Ravi Medical Disposables",
    ),
}  # fmt: skip

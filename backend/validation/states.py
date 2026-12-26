"""GST state codes (the first two digits of a GSTIN)."""

STATE_CODES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan",
    "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh",
    "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya",
    "18": "Assam", "19": "West Bengal", "20": "Jharkhand", "21": "Odisha",
    "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka",
    "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh",
    "38": "Ladakh", "97": "Other Territory",
}  # fmt: skip


def _key(name: str) -> str:
    return "".join(ch for ch in name.lower().replace("&", "and") if ch.isalpha())


_BY_NAME = {_key(name): code for code, name in STATE_CODES.items()}


def state_code(place: str | None) -> str | None:
    """Read "36", "36-Telangana", "Telangana (36)" or "Telangana"."""
    if not place:
        return None
    digits = "".join(ch for ch in place if ch.isdigit())
    if digits.zfill(2) in STATE_CODES and len(digits) <= 2:
        return digits.zfill(2)
    return _BY_NAME.get(_key(place))

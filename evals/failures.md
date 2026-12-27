# Where the text-only runs go wrong

Made with `uv run python evals/failures.py`. All invoices are synthetic.

## public_v1_gemini_text

Unusable answers (not the invoice JSON): 0 of 20. In the other answers, 191 values are wrong: 159 where the right value is not in the text, 32 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| line.description | 26 | 3 |
| line.quantity | 14 | 9 |
| line.hsn_sac | 20 | 2 |
| line.taxable_value | 21 | 0 |
| line.tax_rate | 15 | 5 |
| line.unit_price | 17 | 1 |
| buyer_gstin | 10 | 1 |
| supplier_gstin | 9 | 0 |
| place_of_supply | 2 | 5 |
| round_off | 0 | 5 |
| invoice_number | 5 | 0 |
| invoice_date | 4 | 0 |
| taxable_value | 4 | 0 |
| cgst | 3 | 0 |
| sgst | 3 | 0 |
| total | 3 | 0 |
| igst | 1 | 1 |
| vendor_name | 2 | 0 |

- syn_0_00013.jpg `line.description`: expected `Cotton Shirt` (right value in the text)
- syn_0_00034.jpg `round_off`: expected `-0.34` (right value in the text)
- syn_0_00034.jpg `line.tax_rate`: expected `5.0` (right value in the text)
- syn_0_00040.png `line.quantity`: expected `4.0` (right value in the text)
- syn_0_00000.png `line.description`: expected `Laptop 14 inch i5` (right value not in the text)
- syn_0_00008.jpg `buyer_gstin`: expected `27IAVCX4837X1ZE` (right value not in the text)
- syn_0_00008.jpg `igst`: expected `44707.2` (right value not in the text)
- syn_0_00008.jpg `line.description`: expected `Split AC 1.5 Ton` (right value not in the text)

## public_v1_qwen-base-nofence_text

Unusable answers (not the invoice JSON): 12 of 20. In the other answers, 172 values are wrong: 104 where the right value is not in the text, 68 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| line.quantity | 10 | 10 |
| line.description | 14 | 6 |
| line.hsn_sac | 12 | 7 |
| line.taxable_value | 13 | 5 |
| line.unit_price | 10 | 8 |
| line.tax_rate | 10 | 3 |
| place_of_supply | 2 | 6 |
| cgst | 3 | 4 |
| sgst | 3 | 4 |
| buyer_gstin | 5 | 1 |
| cess | 0 | 5 |
| supplier_gstin | 5 | 0 |
| round_off | 0 | 4 |
| invoice_date | 4 | 0 |
| taxable_value | 4 | 0 |
| igst | 0 | 4 |
| total | 4 | 0 |
| invoice_number | 3 | 0 |
| vendor_name | 2 | 1 |

- syn_0_00013.jpg `place_of_supply`: expected `Gujarat (24)`, answer `Gujarat` (right value in the text)
- syn_0_00013.jpg `cgst`: expected `0.0`, answer `5865` (right value in the text)
- syn_0_00013.jpg `sgst`: expected `0.0`, answer `4760` (right value in the text)
- syn_0_00013.jpg `line.description`: expected `Masala Tea 1kg`, answer `Masala Tea` (right value in the text)
- syn_0_00013.jpg `line.description`: expected `Refined Sunflower Oil 15L`, answer `Refined Sunflower Oil` (right value not in the text)
- syn_0_00013.jpg `line.description`: expected `Laptop 14 inch i5`, answer `Laptop` (right value not in the text)
- syn_0_00034.jpg `supplier_gstin`: expected `29NELPX1776G2ZE`, answer `29NELPX1776G22E` (right value not in the text)
- syn_0_00034.jpg `vendor_name`: expected `Sai Stores`, answer `Sai Traders` (right value not in the text)

## public_v1_qwen-base_text

Unusable answers (not the invoice JSON): 20 of 20. In the other answers, 0 values are wrong: 0 where the right value is not in the text, 0 where it is.

## public_v1_qwen-lora_text

Unusable answers (not the invoice JSON): 2 of 20. In the other answers, 277 values are wrong: 154 where the right value is not in the text, 123 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| line.description | 25 | 18 |
| line.quantity | 15 | 20 |
| line.hsn_sac | 21 | 14 |
| line.unit_price | 18 | 13 |
| line.taxable_value | 21 | 9 |
| line.tax_rate | 10 | 9 |
| place_of_supply | 2 | 14 |
| buyer_gstin | 9 | 3 |
| supplier_gstin | 7 | 3 |
| round_off | 0 | 6 |
| invoice_number | 5 | 1 |
| igst | 1 | 5 |
| invoice_date | 4 | 1 |
| taxable_value | 5 | 0 |
| vendor_name | 2 | 3 |
| cgst | 3 | 1 |
| sgst | 3 | 1 |
| total | 3 | 0 |
| line.extra | 0 | 2 |

- syn_0_00000.png `place_of_supply`: expected `Delhi (07)`, answer `Delhi` (right value in the text)
- syn_0_00000.png `line.description`: expected `Masala Tea 1kg`, answer `Masala Tea` (right value in the text)
- syn_0_00000.png `line.description`: expected `Ceiling Fan 1200mm`, answer `Ceiling Fan (1200mm)` (right value in the text)
- syn_0_00000.png `line.tax_rate`: expected `18.0`, answer `5` (right value in the text)
- syn_0_00000.png `line.description`: expected `Laptop 14 inch i5`, answer `Laptop (14 inch i5)` (right value not in the text)
- syn_0_00008.jpg `buyer_gstin`: expected `27IAVCX4837X1ZE`, answer `271AVCZXZ1ZI` (right value not in the text)
- syn_0_00008.jpg `igst`: expected `44707.2`, answer `15` (right value not in the text)
- syn_0_00008.jpg `line.description`: expected `Split AC 1.5 Ton`, answer `3666264` (right value not in the text)

## test_v1_gemini_text

Unusable answers (not the invoice JSON): 0 of 120. In the other answers, 68 values are wrong: 55 where the right value is not in the text, 13 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| buyer_gstin | 22 | 0 |
| line.quantity | 7 | 6 |
| supplier_gstin | 13 | 0 |
| line.tax_rate | 5 | 3 |
| line.unit_price | 4 | 0 |
| invoice_number | 1 | 2 |
| line.taxable_value | 2 | 0 |
| round_off | 0 | 1 |
| igst | 1 | 0 |
| sgst | 0 | 1 |

- synthetic_test_0023.jpg `line.quantity`: expected `3` (right value in the text)
- synthetic_test_0023.jpg `line.quantity`: expected `6` (right value in the text)
- synthetic_test_0038.jpg `line.quantity`: expected `1` (right value in the text)
- synthetic_test_0041.jpg `line.quantity`: expected `5` (right value in the text)
- synthetic_test_0002.jpg `supplier_gstin`: expected `36AKJWS6365H1Z8` (right value not in the text)
- synthetic_test_0002.jpg `buyer_gstin`: expected `36AAACS1234K1ZI` (right value not in the text)
- synthetic_test_0005.jpg `buyer_gstin`: expected `36AAACS1234K1ZI` (right value not in the text)
- synthetic_test_0008.jpg `buyer_gstin`: expected `36AAACS1234K1ZI` (right value not in the text)

## test_v1_qwen-base-nofence-byvalue_text

Unusable answers (not the invoice JSON): 36 of 120. In the other answers, 419 values are wrong: 28 where the right value is not in the text, 391 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| sgst | 0 | 68 |
| cgst | 0 | 67 |
| line.unit_price | 4 | 52 |
| cess | 0 | 47 |
| line.taxable_value | 2 | 40 |
| line.tax_rate | 0 | 38 |
| place_of_supply | 0 | 26 |
| line.quantity | 1 | 24 |
| buyer_gstin | 14 | 1 |
| supplier_gstin | 7 | 4 |
| igst | 0 | 9 |
| line.description | 0 | 5 |
| invoice_date | 0 | 4 |
| taxable_value | 0 | 2 |
| line.hsn_sac | 0 | 2 |
| round_off | 0 | 1 |
| invoice_number | 0 | 1 |

- synthetic_test_0000.pdf `place_of_supply`: expected `36 - Telangana`, answer `Telangana` (right value in the text)
- synthetic_test_0000.pdf `cgst`: expected `None`, answer `711.22` (right value in the text)
- synthetic_test_0000.pdf `sgst`: expected `None`, answer `711.22` (right value in the text)
- synthetic_test_0000.pdf `cess`: expected `None`, answer `-0.34` (right value in the text)
- synthetic_test_0008.jpg `buyer_gstin`: expected `36AAACS1234K1ZI`, answer `36AAACS1234K12ZI` (right value not in the text)
- synthetic_test_0011.jpg `buyer_gstin`: expected `36AAACS1234K1ZI`, answer `36AAACS1234K1Z1I` (right value not in the text)
- synthetic_test_0017.jpg `buyer_gstin`: expected `36AAACS1234K1ZI`, answer `36AAACS1234K1Z1` (right value not in the text)
- synthetic_test_0026.jpg `supplier_gstin`: expected `33XJZTJ9205C1Z9`, answer `33XJZTJ9205C129` (right value not in the text)

## test_v1_qwen-base-nofence_text

Unusable answers (not the invoice JSON): 36 of 120. In the other answers, 588 values are wrong: 28 where the right value is not in the text, 560 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| line.taxable_value | 2 | 78 |
| sgst | 0 | 73 |
| cgst | 0 | 72 |
| cess | 0 | 68 |
| line.unit_price | 4 | 61 |
| total | 0 | 60 |
| line.tax_rate | 0 | 43 |
| place_of_supply | 0 | 26 |
| line.quantity | 1 | 24 |
| igst | 0 | 23 |
| buyer_gstin | 14 | 1 |
| supplier_gstin | 7 | 4 |
| taxable_value | 0 | 10 |
| round_off | 0 | 5 |
| line.description | 0 | 5 |
| invoice_date | 0 | 4 |
| line.hsn_sac | 0 | 2 |
| invoice_number | 0 | 1 |

- synthetic_test_0000.pdf `place_of_supply`: expected `36 - Telangana`, answer `Telangana` (right value in the text)
- synthetic_test_0000.pdf `cgst`: expected `None`, answer `711.22` (right value in the text)
- synthetic_test_0000.pdf `sgst`: expected `None`, answer `711.22` (right value in the text)
- synthetic_test_0000.pdf `cess`: expected `None`, answer `-0.34` (right value in the text)
- synthetic_test_0008.jpg `buyer_gstin`: expected `36AAACS1234K1ZI`, answer `36AAACS1234K12ZI` (right value not in the text)
- synthetic_test_0011.jpg `buyer_gstin`: expected `36AAACS1234K1ZI`, answer `36AAACS1234K1Z1I` (right value not in the text)
- synthetic_test_0017.jpg `buyer_gstin`: expected `36AAACS1234K1ZI`, answer `36AAACS1234K1Z1` (right value not in the text)
- synthetic_test_0026.jpg `supplier_gstin`: expected `33XJZTJ9205C1Z9`, answer `33XJZTJ9205C129` (right value not in the text)

## test_v1_qwen-base_text

Unusable answers (not the invoice JSON): 120 of 120. In the other answers, 0 values are wrong: 0 where the right value is not in the text, 0 where it is.

## test_v1_qwen-lora-byvalue_text

Unusable answers (not the invoice JSON): 0 of 120. In the other answers, 63 values are wrong: 18 where the right value is not in the text, 45 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| line.tax_rate | 2 | 16 |
| place_of_supply | 0 | 11 |
| supplier_gstin | 6 | 4 |
| line.quantity | 4 | 5 |
| invoice_date | 0 | 6 |
| line.taxable_value | 2 | 1 |
| line.unit_price | 2 | 0 |
| round_off | 0 | 1 |
| igst | 1 | 0 |
| cess | 0 | 1 |
| invoice_number | 1 | 0 |

- synthetic_test_0005.jpg `supplier_gstin`: expected `27ERBSA7123F1Z1`, answer `27ERBSA7123F1ZI` (right value in the text)
- synthetic_test_0007.pdf `line.tax_rate`: expected `18`, answer `5` (right value in the text)
- synthetic_test_0008.jpg `supplier_gstin`: expected `29DZHCZ6280F1ZC`, answer `29DZHCHZ6280F1ZC` (right value in the text)
- synthetic_test_0008.jpg `place_of_supply`: expected `36 - Telangana`, answer `36-Telangana` (right value in the text)
- synthetic_test_0014.jpg `line.tax_rate`: expected `5`, answer `18` (right value not in the text)
- synthetic_test_0026.jpg `supplier_gstin`: expected `33XJZTJ9205C1Z9`, answer `33JZTJ9205C1Z9` (right value not in the text)
- synthetic_test_0041.jpg `supplier_gstin`: expected `27UTDDJ5077D1ZW`, answer `27UTDDJ077D1ZW` (right value not in the text)
- synthetic_test_0041.jpg `line.quantity`: expected `3`, answer `7` (right value not in the text)

## test_v1_qwen-lora_text

Unusable answers (not the invoice JSON): 0 of 120. In the other answers, 63 values are wrong: 18 where the right value is not in the text, 45 where it is.

| Field | Not in the text | In the text, still wrong |
|---|---|---|
| line.tax_rate | 2 | 16 |
| place_of_supply | 0 | 11 |
| supplier_gstin | 6 | 4 |
| line.quantity | 4 | 5 |
| invoice_date | 0 | 6 |
| line.taxable_value | 2 | 1 |
| line.unit_price | 2 | 0 |
| round_off | 0 | 1 |
| igst | 1 | 0 |
| cess | 0 | 1 |
| invoice_number | 1 | 0 |

- synthetic_test_0005.jpg `supplier_gstin`: expected `27ERBSA7123F1Z1`, answer `27ERBSA7123F1ZI` (right value in the text)
- synthetic_test_0007.pdf `line.tax_rate`: expected `18`, answer `5` (right value in the text)
- synthetic_test_0008.jpg `supplier_gstin`: expected `29DZHCZ6280F1ZC`, answer `29DZHCHZ6280F1ZC` (right value in the text)
- synthetic_test_0008.jpg `place_of_supply`: expected `36 - Telangana`, answer `36-Telangana` (right value in the text)
- synthetic_test_0014.jpg `line.tax_rate`: expected `5`, answer `18` (right value not in the text)
- synthetic_test_0026.jpg `supplier_gstin`: expected `33XJZTJ9205C1Z9`, answer `33JZTJ9205C1Z9` (right value not in the text)
- synthetic_test_0041.jpg `supplier_gstin`: expected `27UTDDJ5077D1ZW`, answer `27UTDDJ077D1ZW` (right value not in the text)
- synthetic_test_0041.jpg `line.quantity`: expected `3`, answer `7` (right value not in the text)

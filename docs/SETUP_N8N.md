# Gmail and Google Sheets setup

Use a separate test Gmail account, not your personal one.

## 1. Google Cloud (signed in as the test account)

1. Open <https://console.cloud.google.com> and create a project.
2. Under "APIs & Services", enable **Gmail API**, **Google Sheets API** and **Google Drive API**.
3. Set up the OAuth consent screen: user type **External**, keep it in **Testing**, and add the test
   Gmail address as a test user.
4. Create credentials → **OAuth client ID** → **Web application**. Add this redirect URI, using your
   `N8N_PORT`: `http://localhost:5678/rest/oauth2-credential/callback`.
5. Keep the client ID and secret for step 3. Enter them only in n8n.

## 2. The sheet

Create a Google Sheet, rename its first tab to `Invoices`, and paste this header into row 1
(select cell A1 first; the columns are separated by tabs):

```
invoice_id	invoice_date	vendor_name	supplier_gstin	invoice_number	place_of_supply	taxable_value	cgst	sgst	igst	cess	total
```

In `.env` set:

- `GOOGLE_SHEET_ID`: the long id in the sheet's URL, between `/d/` and `/edit`.
- `ALLOWED_SENDERS`: the address you will send test invoices **from**.

Apply it with `docker compose -f infra/docker-compose.yml up -d`.

## 3. n8n

1. With the services up, run `sh n8n/setup.sh` once. It adds the backend API key and both workflows.
2. Open `http://localhost:5678` and create the local n8n owner account.
3. Open **Invoice intake from Gmail**, open the Gmail node, create a new credential with the client
   ID and secret, and sign in with the test account. Then **Publish** the workflow.
4. Do the same in **Export approved invoices to Sheets** for the Google Sheets node.

## Check

Email a PDF invoice from an allowed address to the test account. Within about two minutes it is in
the review screen (if flagged) or in the sheet (if approved).

While the OAuth app is in "Testing", Google may ask you to sign in again after about a week.
Open the credential in n8n and reconnect.

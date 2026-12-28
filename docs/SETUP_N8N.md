# Gmail and Google Sheets setup

Use a separate test Gmail account, not your personal one.

## 1. Google Cloud (signed in as the test account)

1. Open <https://console.cloud.google.com> and create a project.
2. Under "APIs & Services", enable **Gmail API**, **Google Sheets API** and **Google Drive API**.
3. Under "Google Auth Platform", set up the app: audience **External**, keep it in **Testing**, and add
   the test Gmail address as a test user.
4. **Clients** → **Create client** → **Web application**. Add this redirect URI, using your
   `N8N_PORT`: `http://localhost:5678/rest/oauth2-credential/callback`.
5. Copy the client ID and secret at once (the secret may be shown only once). Enter them only in n8n.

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

Wait two minutes after publishing: mail that arrived before the workflow's first check is skipped.
Then email a PDF invoice from an allowed address to the test account. Within about two minutes it is in
the review screen (if flagged) or in the sheet (if approved).

While the OAuth app is in "Testing", Google may ask you to sign in again after about a week.
Open the credential in n8n and reconnect.

/** Read at request time, so one build works everywhere. */
export function config() {
  const { BACKEND_URL, API_KEY, REVIEW_PASSWORD, PUBLIC_DEMO, MAX_UPLOAD_MB } = process.env;
  if (!BACKEND_URL || !API_KEY) throw new Error("Set BACKEND_URL and API_KEY.");
  // A public demo of made-up invoices: anyone may use it, so no password is asked for.
  const publicDemo = PUBLIC_DEMO === "true";
  const password = publicDemo ? "" : (REVIEW_PASSWORD ?? "");
  return {
    backendUrl: BACKEND_URL,
    apiKey: API_KEY,
    password,
    publicDemo,
    secret: `${API_KEY}\n${password}`,
    maxUploadMb: Number(MAX_UPLOAD_MB) || 10,
  };
}

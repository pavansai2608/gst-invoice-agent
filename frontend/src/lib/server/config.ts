/** Read at request time, so one build works everywhere. */
export function config() {
  const { BACKEND_URL, API_KEY, REVIEW_PASSWORD, MAX_UPLOAD_MB } = process.env;
  if (!BACKEND_URL || !API_KEY) throw new Error("Set BACKEND_URL and API_KEY.");
  const password = REVIEW_PASSWORD ?? "";
  return {
    backendUrl: BACKEND_URL,
    apiKey: API_KEY,
    password,
    secret: `${API_KEY}\n${password}`,
    maxUploadMb: Number(MAX_UPLOAD_MB) || 10,
  };
}

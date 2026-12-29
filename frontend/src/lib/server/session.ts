/** Sign-in checks for pages. */
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { COOKIE, isLocalHost, validSession } from "../auth";
import { backend } from "./backend";
import { config } from "./config";

export async function isSignedIn(): Promise<boolean> {
  // Read the request first, so that pages are never built ahead of time.
  const [jar, incoming] = [await cookies(), await headers()];
  const { password, publicDemo, secret } = config();
  if (!password) return publicDemo || isLocalHost(incoming.get("host"));
  return validSession(jar.get(COOKIE)?.value, secret);
}

/** Read from the backend for a page. Nothing is fetched for someone who is not signed in. */
export async function read<T>(path: string): Promise<T | null> {
  if (!(await isSignedIn())) redirect("/sign-in");
  const response = await backend(path);
  if (response.status === 404 || response.status === 422) return null;
  if (!response.ok) throw new Error(`Backend answered ${response.status}`);
  return (await response.json()) as T;
}

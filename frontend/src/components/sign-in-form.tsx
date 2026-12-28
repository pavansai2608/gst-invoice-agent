"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { sendJson } from "@/lib/client";

export function SignInForm() {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!password) return setError("Enter the password.");
    setBusy(true);
    const result = await sendJson("/api/session", { password });
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- a full load picks up the new cookie everywhere
    if (result.ok) return location.assign("/");
    setError(result.message);
    setBusy(false);
  }

  return (
    <form onSubmit={submit} className="mt-6 space-y-3" noValidate>
      <Label htmlFor="password">Password</Label>
      <Input
        id="password"
        type="password"
        autoComplete="current-password"
        maxLength={200}
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? "password-error" : undefined}
      />
      {error ? (
        <p id="password-error" role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
      <Button type="submit" className="w-full" disabled={busy}>
        {busy ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}

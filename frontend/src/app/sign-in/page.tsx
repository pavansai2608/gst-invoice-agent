import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { SignInForm } from "@/components/sign-in-form";
import { config } from "@/lib/server/config";
import { isSignedIn } from "@/lib/server/session";

export const metadata: Metadata = { title: "Sign in" };

export default async function SignIn() {
  if (await isSignedIn()) redirect("/");
  return (
    <main className="mx-auto w-full max-w-sm px-4 py-16">
      <div className="border-b-4 border-double border-foreground pb-3">
        <h1 className="text-2xl font-semibold">GST purchase register</h1>
      </div>
      {config().password ? (
        <SignInForm />
      ) : (
        <p className="mt-6 text-muted-foreground">
          No password is set, so this screen only opens on the computer it runs on. Set REVIEW_PASSWORD to use it from
          elsewhere.
        </p>
      )}
    </main>
  );
}

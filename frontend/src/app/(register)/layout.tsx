import { Header } from "@/components/header";
import { config } from "@/lib/server/config";
import { read } from "@/lib/server/session";
import type { Invoice } from "@/lib/types";

export default async function RegisterLayout({ children }: { children: React.ReactNode }) {
  const waiting = await read<Invoice[]>("/invoices?status=needs_review&limit=200");
  const { password, maxUploadMb } = config();
  return (
    <>
      <a href="#content" className="sr-only focus:not-sr-only focus:bg-card focus:px-4 focus:py-2 focus:underline">
        Skip to content
      </a>
      <Header waiting={waiting?.length ?? 0} canSignOut={Boolean(password)} maxUploadMb={maxUploadMb} />
      <main id="content" className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 md:px-6">{children}</main>
    </>
  );
}

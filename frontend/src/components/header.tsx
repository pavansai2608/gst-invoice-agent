"use client";

import { LogOut } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { AddInvoice } from "@/components/add-invoice";
import { sendJson } from "@/lib/client";
import { cn } from "cn";

type Props = { waiting: number; canSignOut: boolean; maxUploadMb: number };

export function Header({ waiting, canSignOut, maxUploadMb }: Props) {
  const path = usePathname();
  const link = (href: string) =>
    cn(
      "flex h-12 items-center gap-2 border-b-2 border-transparent px-1 text-muted-foreground hover:text-foreground",
      path === href && "border-primary font-medium text-foreground",
    );

  async function signOut() {
    await sendJson("/api/session", {}, "DELETE");
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- a full load drops every cached page
    location.assign("/sign-in");
  }

  return (
    <header className="border-b bg-card">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 px-4 md:px-6">
        <p className="py-3 font-semibold md:py-0">GST purchase register</p>
        <nav aria-label="Main" className="order-last flex w-full gap-5 md:order-none md:w-auto">
          <Link href="/" className={link("/")} aria-current={path === "/" ? "page" : undefined}>
            To review
            <span className="rounded-sm bg-secondary px-1.5 text-sm font-medium text-foreground">{waiting}</span>
          </Link>
          <Link href="/approved" className={link("/approved")} aria-current={path === "/approved" ? "page" : undefined}>
            Approved
          </Link>
          {canSignOut ? (
            <button type="button" onClick={signOut} className={cn(link(""), "ml-auto cursor-pointer md:ml-0")}>
              <LogOut aria-hidden className="size-4" />
              Sign out
            </button>
          ) : null}
        </nav>
        <div className="ml-auto py-2">
          <AddInvoice maxUploadMb={maxUploadMb} />
        </div>
      </div>
    </header>
  );
}

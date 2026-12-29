"use client";

import { LogOut } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { AddInvoice } from "@/components/add-invoice";
import { sendJson } from "@/lib/client";
import { cn } from "cn";

type Props = { waiting: number; canSignOut: boolean };

export function Header({ waiting, canSignOut }: Props) {
  const path = usePathname();
  const link = (current: boolean) =>
    cn(
      "flex h-12 items-center gap-2 border-b-[3px] border-transparent text-bar-foreground outline-band hover:text-white focus-visible:outline-2 md:h-16",
      current && "border-band font-medium text-white",
    );

  async function signOut() {
    await sendJson("/api/session", {}, "DELETE");
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- a full load drops every cached page
    location.assign("/sign-in");
  }

  return (
    <header className="bg-bar text-white">
      <div className="page flex flex-wrap items-center gap-x-8">
        <p className="py-3 text-lg font-semibold md:py-0">GST register</p>
        <nav aria-label="Main" className="order-last flex w-full gap-6 md:order-none md:w-auto">
          <Link href="/" className={link(path === "/")} aria-current={path === "/" ? "page" : undefined}>
            To review
            <span className="rounded-md bg-white/15 px-1.5 text-sm font-medium text-white">{waiting}</span>
          </Link>
          <Link href="/approved" className={link(path === "/approved")} aria-current={path === "/approved" ? "page" : undefined}>
            Approved
          </Link>
          <Link href="/approved#tally" className={link(false)}>
            Tally export
          </Link>
          {canSignOut ? (
            <button type="button" onClick={signOut} className={cn(link(false), "ml-auto cursor-pointer md:ml-0")}>
              <LogOut aria-hidden className="size-4" />
              Sign out
            </button>
          ) : null}
        </nav>
        {/* The first page has its own drop area. */}
        {path === "/" ? null : (
          <div className="ml-auto py-2">
            <AddInvoice />
          </div>
        )}
      </div>
    </header>
  );
}

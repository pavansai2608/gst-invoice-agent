import Link from "next/link";

export default function NotFound() {
  return (
    <div className="page pt-6">
    <div className="rounded-xl border bg-card px-4 py-12">
      <h1 className="text-xl font-semibold">This invoice is not in the register</h1>
      <p className="mt-2 text-muted-foreground">Check the address, or open it from the list.</p>
      <Link href="/" className="mt-4 inline-block text-primary underline underline-offset-4">
        Go to the review list
      </Link>
    </div>
    </div>
  );
}

/** The pages as pictures, which every phone can show. */
export function DocumentPages({ id, pages }: { id: string; pages: number }) {
  if (!pages) return <p className="border bg-card p-4 text-muted-foreground">The document cannot be shown.</p>;
  return (
    <div
      tabIndex={0}
      aria-label="Original document"
      role="region"
      className="space-y-3 lg:max-h-[calc(100vh-2rem)] lg:overflow-auto"
    >
      {Array.from({ length: pages }, (_, index) => (
        // eslint-disable-next-line @next/next/no-img-element -- private pictures, never optimised or cached publicly
        <img
          key={index}
          src={`/api/invoices/${id}/pages/${index + 1}`}
          alt={`Page ${index + 1} of the invoice`}
          loading={index ? "lazy" : undefined}
          className="w-full border bg-card"
        />
      ))}
    </div>
  );
}

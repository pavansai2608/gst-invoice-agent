import type { Status } from "@/lib/types";
import { cn } from "cn";

const LOOK: Record<Status, [string, string]> = {
  needs_review: ["Needs review", "bg-check-bg text-check"],
  approved: ["Approved", "bg-ok-bg text-ok"],
  rejected: ["Rejected", "bg-problem-bg text-destructive"],
  failed: ["Could not be read", "bg-problem-bg text-destructive"],
};

export function StatusLabel({ status }: { status: Status }) {
  const [words, colours] = LOOK[status];
  return <span className={cn("rounded-sm px-2 py-0.5 text-sm font-medium", colours)}>{words}</span>;
}

import { cn } from "@/lib/utils";

export function Logo({ dark = false, className }: { dark?: boolean; className?: string }) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div
        className={cn(
          "flex h-9 w-9 -rotate-6 items-center justify-center rounded-lg border-2 bg-tangerine font-display text-lg font-extrabold leading-none",
          dark ? "border-paper text-ink" : "border-ink text-ink shadow-pop-sm"
        )}
      >
        ₹
      </div>
      <span
        className={cn(
          "font-display text-xl font-extrabold tracking-tight",
          dark ? "text-paper" : "text-ink"
        )}
      >
        creatorpay<span className="text-tangerine">.ai</span>
      </span>
    </div>
  );
}

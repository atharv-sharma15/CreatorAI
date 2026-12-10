"use client";

import React from "react";
import { cn } from "@/lib/utils";
import type { CollaborationStatus, FollowUpStatus, FollowUpTier } from "@/types/api";

export const Button = React.forwardRef<
  HTMLButtonElement,
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: "primary" | "secondary" | "outline" | "ghost" | "danger";
    size?: "sm" | "md" | "lg";
  }
>(({ className, variant = "primary", size = "md", ...props }, ref) => {
  const variants = {
    primary:
      "border-2 border-ink bg-ink text-paper shadow-pop-orange hover:-translate-y-0.5 hover:shadow-[4px_5px_0_0_#ff5f1f] active:translate-y-0 active:shadow-none",
    secondary:
      "border-2 border-ink bg-butter text-ink shadow-pop-sm hover:-translate-y-0.5 hover:shadow-pop active:translate-y-0 active:shadow-none",
    outline:
      "border-2 border-ink bg-white text-ink shadow-pop-sm hover:-translate-y-0.5 hover:shadow-pop active:translate-y-0 active:shadow-none",
    ghost: "border-2 border-transparent text-slate-700 hover:bg-ink/5 hover:text-ink",
    danger:
      "border-2 border-ink bg-rose-500 text-white shadow-pop-sm hover:-translate-y-0.5 hover:shadow-pop active:translate-y-0 active:shadow-none",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs",
    md: "px-4 py-2 text-sm",
    lg: "px-5 py-2.5 text-base",
  };

  return (
    <button
      ref={ref}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-xl font-bold transition-all duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-tangerine focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-40",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
});
Button.displayName = "Button";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "w-full rounded-xl border-2 border-ink/20 bg-white px-3 py-2 text-sm font-medium text-ink placeholder:font-normal placeholder:text-slate-400 transition-all focus:border-ink focus:shadow-[3px_3px_0_0_#ffb48f] focus:outline-none disabled:bg-slate-100",
        className
      )}
      {...props}
    />
  )
);
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        "w-full rounded-xl border-2 border-ink/20 bg-white px-3 py-2 text-sm font-medium text-ink placeholder:font-normal placeholder:text-slate-400 transition-all focus:border-ink focus:shadow-[3px_3px_0_0_#ffb48f] focus:outline-none disabled:bg-slate-100",
        className
      )}
      {...props}
    />
  )
);
Textarea.displayName = "Textarea";

export function Label({
  className,
  ...props
}: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label
      className={cn("mb-1.5 block text-[11px] font-bold uppercase tracking-wider text-slate-600", className)}
      {...props}
    />
  );
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("rounded-2xl border-2 border-ink bg-white shadow-pop", className)}
      {...props}
    />
  );
}

const STATUS_STYLES: Record<CollaborationStatus, string> = {
  ACTIVE: "bg-skyblue text-ink",
  PAYMENT_PENDING: "bg-butter text-ink",
  OVERDUE: "bg-tangerine text-white",
  PAID: "bg-mint text-ink",
  CANCELLED: "bg-slate-200 text-slate-600",
};

const STATUS_LABELS: Record<CollaborationStatus, string> = {
  ACTIVE: "Active",
  PAYMENT_PENDING: "Due soon",
  OVERDUE: "Overdue",
  PAID: "Paid",
  CANCELLED: "Cancelled",
};

export function StatusBadge({ status }: { status: CollaborationStatus }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border-2 border-ink px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wide",
        STATUS_STYLES[status]
      )}
    >
      {STATUS_LABELS[status]}
    </span>
  );
}

const TIER_STYLES: Record<FollowUpTier, string> = {
  DUE_SOON: "bg-skyblue",
  SOFT: "bg-lilac",
  FIRM: "bg-butter",
  ESCALATION: "bg-orange-300",
  FINAL: "bg-tangerine text-white",
};

const TIER_LABELS: Record<FollowUpTier, string> = {
  DUE_SOON: "Heads-up",
  SOFT: "Gentle nudge",
  FIRM: "Firm",
  ESCALATION: "Escalation",
  FINAL: "Final notice",
};

export function TierBadge({ tier }: { tier: FollowUpTier }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border-2 border-ink px-2 py-0.5 text-[11px] font-extrabold uppercase tracking-wide text-ink",
        TIER_STYLES[tier]
      )}
    >
      {TIER_LABELS[tier]}
    </span>
  );
}

const FOLLOWUP_STATUS_STYLES: Record<FollowUpStatus, string> = {
  DRAFT: "bg-butter text-ink",
  SENT: "bg-mint text-ink",
  DISCARDED: "bg-slate-200 text-slate-600",
  FAILED: "bg-rose-500 text-white",
};

export function FollowUpStatusBadge({ status }: { status: FollowUpStatus }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border-2 border-ink px-2 py-0.5 text-[11px] font-extrabold uppercase tracking-wide",
        FOLLOWUP_STATUS_STYLES[status]
      )}
    >
      {status}
    </span>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/60 p-4 backdrop-blur-[2px]">
      <div className="max-h-[90vh] w-full max-w-lg animate-rise overflow-y-auto rounded-2xl border-2 border-ink bg-paper p-6 shadow-pop-lg">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-xl font-extrabold text-ink">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-lg border-2 border-ink bg-white text-sm font-bold text-ink transition-colors hover:bg-butter"
            aria-label="Close modal"
          >
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

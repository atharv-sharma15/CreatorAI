"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { BadgeCheck, Check, Mail, Phone, Wallet } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { profileSchema, type ProfileFormValues } from "@/lib/schemas";
import { useAuth } from "@/components/providers";
import { Button, Card, Input, Label } from "@/components/ui/primitives";

export default function AccountPage() {
  const { user, updateUser } = useAuth();
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      name: user?.name || "",
      phone: user?.phone || "",
      upi_id: user?.upi_id || "",
    },
  });

  useEffect(() => {
    if (user) {
      reset({
        name: user.name,
        phone: user.phone || "",
        upi_id: user.upi_id || "",
      });
    }
  }, [user, reset]);

  const mutation = useMutation({
    mutationFn: (values: ProfileFormValues) =>
      api.updateProfile({
        name: values.name,
        phone: values.phone || null,
        upi_id: values.upi_id || null,
      }),
    onSuccess: (res) => {
      updateUser(res.data);
      setFeedback({ type: "success", text: "Profile saved." });
    },
    onError: (err) => {
      setFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not save profile.",
      });
    },
  });

  if (!user) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold tracking-tight text-ink">Your account</h1>
        <p className="mt-1 text-sm text-slate-600">
          Keep your name and UPI ID up to date so payment reminders sound like you and make it easy for brands to pay.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Profile Form */}
        <Card className="p-6 lg:col-span-2">
          <h2 className="mb-1 text-xl font-extrabold text-ink">Creator profile & payout details</h2>
          <p className="mb-5 text-xs text-slate-500">
            Your display name signs off your payment nudges. Adding your UPI ID lets drafts optionally include where to pay.
          </p>

          {feedback && (
            <div
              className={`mb-4 rounded-xl border-2 px-3.5 py-2.5 text-xs font-bold ${
                feedback.type === "error"
                  ? "border-ink bg-rose-100 text-rose-800"
                  : "border-ink bg-mint text-ink"
              }`}
            >
              {feedback.text}
            </div>
          )}

          <form onSubmit={handleSubmit((vals) => mutation.mutate(vals))} className="space-y-4">
            <div>
              <Label htmlFor="profile_name">Display Name</Label>
              <Input id="profile_name" placeholder="Priya Sharma" {...register("name")} />
              {errors.name && <p className="mt-1 text-xs font-medium text-rose-600">{errors.name.message}</p>}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="profile_phone">Phone / WhatsApp (optional)</Label>
                <div className="relative">
                  <Phone className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input
                    id="profile_phone"
                    className="pl-9"
                    placeholder="+919876543210"
                    {...register("phone")}
                  />
                </div>
                {errors.phone && <p className="mt-1 text-xs font-medium text-rose-600">{errors.phone.message}</p>}
              </div>

              <div>
                <Label htmlFor="profile_upi">UPI ID (optional)</Label>
                <div className="relative">
                  <Wallet className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input
                    id="profile_upi"
                    className="pl-9"
                    placeholder="priya@okicici"
                    {...register("upi_id")}
                  />
                </div>
                {errors.upi_id && <p className="mt-1 text-xs font-medium text-rose-600">{errors.upi_id.message}</p>}
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <Button type="submit" disabled={mutation.isPending || !isDirty}>
                <Check className="h-4 w-4" />
                {mutation.isPending ? "Saving..." : "Save changes"}
              </Button>
            </div>
          </form>
        </Card>

        {/* Sign-in & Security Summary */}
        <Card className="p-6">
          <h2 className="mb-4 text-xl font-extrabold text-ink">Sign-in & security</h2>
          <dl className="space-y-3.5 text-sm">
            <div className="rounded-xl border-2 border-ink/10 bg-slate-50 p-3">
              <dt className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                <Mail className="h-3.5 w-3.5" /> Email address
              </dt>
              <dd className="mt-1 break-all font-bold text-ink">{user.email}</dd>
            </div>

            <div className="flex items-center justify-between border-b border-ink/10 pb-2.5">
              <dt className="text-xs font-bold uppercase tracking-wider text-slate-500">Verification</dt>
              <dd>
                {user.email_verified ? (
                  <span className="inline-flex items-center gap-1 rounded-full border-2 border-ink bg-mint px-2.5 py-0.5 text-[11px] font-extrabold text-ink">
                    <BadgeCheck className="h-3.5 w-3.5" /> Verified
                  </span>
                ) : (
                  <span className="inline-flex items-center rounded-full border-2 border-ink bg-butter px-2.5 py-0.5 text-[11px] font-extrabold text-ink">
                    Unverified
                  </span>
                )}
              </dd>
            </div>

            <div className="flex items-center justify-between">
              <dt className="text-xs font-bold uppercase tracking-wider text-slate-500">Login method</dt>
              <dd className="rounded-lg border-2 border-ink/20 bg-white px-2.5 py-0.5 text-xs font-bold capitalize text-ink">
                {user.auth_provider === "google"
                  ? "Google + OTP"
                  : user.auth_provider === "otp"
                  ? "Email OTP"
                  : "Email & Password"}
              </dd>
            </div>
          </dl>
        </Card>
      </div>
    </div>
  );
}

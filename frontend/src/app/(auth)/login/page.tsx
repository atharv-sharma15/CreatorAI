"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Mail, MessageCircle, Sparkles } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import {
  loginSchema,
  otpRequestSchema,
  type LoginFormValues,
  type OTPRequestFormValues,
} from "@/lib/schemas";
import type { AuthPayload, OTPChallengeResponse } from "@/types/api";
import { useAuth } from "@/components/providers";
import { GoogleSignInSection } from "@/components/GoogleSignInSection";
import { OTPVerificationStep } from "@/components/OTPVerificationStep";
import { Button, Card, Input, Label } from "@/components/ui/primitives";

export default function LoginPage() {
  const router = useRouter();
  const { setSession } = useAuth();
  const [mode, setMode] = useState<"otp" | "password">("otp");
  const [otpChallenge, setOtpChallenge] = useState<OTPChallengeResponse | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const passwordForm = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const otpForm = useForm<OTPRequestFormValues>({
    resolver: zodResolver(otpRequestSchema),
    defaultValues: { email: "", channel: "EMAIL", phone: "" },
  });

  const selectedOtpChannel = otpForm.watch("channel");

  const finishLogin = (auth: AuthPayload) => {
    setSession(auth.access_token, auth.user);
    router.replace("/dashboard");
  };

  const onPasswordSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const res = await api.login(values);
      finishLogin(res.data);
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.message : "Unable to reach server. Check that the backend is running."
      );
    }
  };

  const onOtpRequestSubmit = async (values: OTPRequestFormValues) => {
    setServerError(null);
    if (values.channel === "WHATSAPP" && !values.phone) {
      otpForm.setError("phone", { message: "WhatsApp phone number is required." });
      return;
    }
    try {
      const res = await api.requestOtp({
        email: values.email,
        channel: values.channel,
        phone: values.channel === "WHATSAPP" ? values.phone || undefined : undefined,
      });
      setOtpChallenge(res.data);
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.message : "Unable to send OTP. Check that the backend is running."
      );
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-50 via-indigo-50/40 to-slate-100 p-4">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-md">
            <Sparkles className="h-5 w-5" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">CreatorPay AI</h1>
          <p className="mt-1 text-sm text-slate-600">
            Track brand deals and follow up on overdue payments effortlessly.
          </p>
        </div>

        <Card className="p-6">
          {otpChallenge ? (
            <OTPVerificationStep
              initialChallenge={otpChallenge}
              onSuccess={finishLogin}
              onBack={() => {
                setOtpChallenge(null);
                setServerError(null);
              }}
            />
          ) : (
            <>
              <h2 className="mb-4 text-lg font-semibold text-slate-900">Sign in to your account</h2>

              {serverError && (
                <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
                  {serverError}
                </div>
              )}

              {/* Google Sign-In + Valid OTP */}
              <GoogleSignInSection
                onOtpChallenge={(challenge) => {
                  setServerError(null);
                  setOtpChallenge(challenge);
                }}
                onAuthenticated={finishLogin}
                onError={(msg) => setServerError(msg)}
              />

              <div className="my-5 flex items-center gap-3">
                <div className="h-px flex-1 bg-slate-200" />
                <span className="text-xs font-medium uppercase tracking-wide text-slate-400">or</span>
                <div className="h-px flex-1 bg-slate-200" />
              </div>

              {/* Mode Switcher: OTP vs Password */}
              <div className="mb-4 grid grid-cols-2 rounded-lg bg-slate-100 p-1">
                <button
                  type="button"
                  onClick={() => {
                    setMode("otp");
                    setServerError(null);
                  }}
                  className={`rounded-md py-1.5 text-xs font-semibold transition-colors ${
                    mode === "otp" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Login with OTP
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("password");
                    setServerError(null);
                  }}
                  className={`rounded-md py-1.5 text-xs font-semibold transition-colors ${
                    mode === "password" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Email & Password
                </button>
              </div>

              {mode === "otp" ? (
                <form onSubmit={otpForm.handleSubmit(onOtpRequestSubmit)} className="space-y-4">
                  <div>
                    <Label htmlFor="otp_email">Email</Label>
                    <Input
                      id="otp_email"
                      type="email"
                      placeholder="priya@gmail.com"
                      {...otpForm.register("email")}
                    />
                    {otpForm.formState.errors.email && (
                      <p className="mt-1 text-xs text-rose-600">{otpForm.formState.errors.email.message}</p>
                    )}
                  </div>

                  <div>
                    <Label>Send OTP via</Label>
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => otpForm.setValue("channel", "EMAIL")}
                        className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                          selectedOtpChannel === "EMAIL"
                            ? "border-indigo-600 bg-indigo-50 text-indigo-700"
                            : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                        }`}
                      >
                        <Mail className="h-3.5 w-3.5" /> Email
                      </button>
                      <button
                        type="button"
                        onClick={() => otpForm.setValue("channel", "WHATSAPP")}
                        className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                          selectedOtpChannel === "WHATSAPP"
                            ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                            : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                        }`}
                      >
                        <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
                      </button>
                    </div>
                  </div>

                  {selectedOtpChannel === "WHATSAPP" && (
                    <div>
                      <Label htmlFor="otp_phone">WhatsApp Number</Label>
                      <Input
                        id="otp_phone"
                        placeholder="+919876543210"
                        {...otpForm.register("phone")}
                      />
                      {otpForm.formState.errors.phone && (
                        <p className="mt-1 text-xs text-rose-600">{otpForm.formState.errors.phone.message}</p>
                      )}
                    </div>
                  )}

                  <Button type="submit" className="w-full" disabled={otpForm.formState.isSubmitting}>
                    {otpForm.formState.isSubmitting ? "Sending 6-digit OTP..." : "Send Verification OTP"}
                  </Button>
                </form>
              ) : (
                <form onSubmit={passwordForm.handleSubmit(onPasswordSubmit)} className="space-y-4">
                  <div>
                    <Label htmlFor="email">Email</Label>
                    <Input
                      id="email"
                      type="email"
                      placeholder="priya@gmail.com"
                      {...passwordForm.register("email")}
                    />
                    {passwordForm.formState.errors.email && (
                      <p className="mt-1 text-xs text-rose-600">{passwordForm.formState.errors.email.message}</p>
                    )}
                  </div>

                  <div>
                    <Label htmlFor="password">Password</Label>
                    <Input
                      id="password"
                      type="password"
                      placeholder="••••••••"
                      {...passwordForm.register("password")}
                    />
                    {passwordForm.formState.errors.password && (
                      <p className="mt-1 text-xs text-rose-600">{passwordForm.formState.errors.password.message}</p>
                    )}
                  </div>

                  <Button type="submit" className="w-full" disabled={passwordForm.formState.isSubmitting}>
                    {passwordForm.formState.isSubmitting ? "Signing in..." : "Sign in"}
                  </Button>
                </form>
              )}

              <p className="mt-5 text-center text-sm text-slate-600">
                New to CreatorPay AI?{" "}
                <Link href="/register" className="font-medium text-indigo-600 hover:text-indigo-700">
                  Create an account
                </Link>
              </p>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}

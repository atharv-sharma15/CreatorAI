"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Sparkles } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { registerSchema, type RegisterFormValues } from "@/lib/schemas";
import type { AuthPayload, OTPChallengeResponse } from "@/types/api";
import { useAuth } from "@/components/providers";
import { GoogleSignInSection } from "@/components/GoogleSignInSection";
import { OTPVerificationStep } from "@/components/OTPVerificationStep";
import { Button, Card, Input, Label } from "@/components/ui/primitives";

export default function RegisterPage() {
  const router = useRouter();
  const { setSession } = useAuth();
  const [otpChallenge, setOtpChallenge] = useState<OTPChallengeResponse | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });

  const finishAuth = (auth: AuthPayload) => {
    setSession(auth.access_token, auth.user);
    router.replace("/dashboard");
  };

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      const res = await api.register(values);
      finishAuth(res.data);
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(err.message);
      } else {
        setServerError("Unable to reach server. Check that the backend is running.");
      }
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
          <p className="mt-1 text-sm text-slate-600">Never lose track of a brand payment again.</p>
        </div>

        <Card className="p-6">
          {otpChallenge ? (
            <OTPVerificationStep
              initialChallenge={otpChallenge}
              onSuccess={finishAuth}
              onBack={() => {
                setOtpChallenge(null);
                setServerError(null);
              }}
            />
          ) : (
            <>
              <h2 className="mb-4 text-lg font-semibold text-slate-900">Create your creator account</h2>

              {serverError && (
                <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
                  {serverError}
                </div>
              )}

              <GoogleSignInSection
                onOtpChallenge={(challenge) => {
                  setServerError(null);
                  setOtpChallenge(challenge);
                }}
                onAuthenticated={finishAuth}
                onError={(msg) => setServerError(msg)}
              />

              <div className="my-5 flex items-center gap-3">
                <div className="h-px flex-1 bg-slate-200" />
                <span className="text-xs font-medium uppercase tracking-wide text-slate-400">or</span>
                <div className="h-px flex-1 bg-slate-200" />
              </div>

              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
                <div>
                  <Label htmlFor="name">Full Name</Label>
                  <Input id="name" placeholder="Priya Sharma" {...register("name")} />
                  {errors.name && <p className="mt-1 text-xs text-rose-600">{errors.name.message}</p>}
                </div>

                <div>
                  <Label htmlFor="email">Email</Label>
                  <Input id="email" type="email" placeholder="priya@gmail.com" {...register("email")} />
                  {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
                </div>

                <div>
                  <Label htmlFor="password">Password</Label>
                  <Input
                    id="password"
                    type="password"
                    placeholder="At least 8 chars, letters & numbers"
                    {...register("password")}
                  />
                  {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
                </div>

                <Button type="submit" className="w-full" disabled={isSubmitting}>
                  {isSubmitting ? "Creating account..." : "Create account"}
                </Button>
              </form>

              <p className="mt-5 text-center text-sm text-slate-600">
                Already have an account?{" "}
                <Link href="/login" className="font-medium text-indigo-600 hover:text-indigo-700">
                  Sign in
                </Link>
              </p>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}

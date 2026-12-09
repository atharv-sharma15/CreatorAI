"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, KeyRound, RefreshCw, ShieldCheck } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type { AuthPayload, OTPChallengeResponse } from "@/types/api";
import { Button, Input, Label } from "@/components/ui/primitives";

export function OTPVerificationStep({
  initialChallenge,
  onSuccess,
  onBack,
}: {
  initialChallenge: OTPChallengeResponse;
  onSuccess: (auth: AuthPayload) => void;
  onBack: () => void;
}) {
  const [challenge, setChallenge] = useState<OTPChallengeResponse>(initialChallenge);
  const [otp, setOtp] = useState("");
  const [secondsLeft, setSecondsLeft] = useState(initialChallenge.expires_in);
  const [cooldown, setCooldown] = useState(initialChallenge.resend_cooldown);
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setSecondsLeft((s) => (s > 0 ? s - 1 : 0));
      setCooldown((c) => (c > 0 ? c - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const formatTimer = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}:${String(s).padStart(2, "0")}`;
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);

    if (!/^\d{6}$/.test(otp)) {
      setError("Please enter the 6-digit numeric verification code.");
      return;
    }

    setVerifying(true);
    try {
      const res = await api.verifyOtp(challenge.challenge_id, otp);
      onSuccess(res.data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not verify OTP code.");
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    setError(null);
    setInfo(null);
    setResending(true);
    try {
      const res = await api.resendOtp(challenge.challenge_id);
      setChallenge(res.data);
      setSecondsLeft(res.data.expires_in);
      setCooldown(res.data.resend_cooldown);
      setOtp("");
      setInfo(`A new 6-digit code was sent to ${res.data.masked_target}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not resend verification code.");
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="space-y-4">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900"
      >
        <ArrowLeft className="h-3.5 w-3.5" /> Back to sign-in options
      </button>

      <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <ShieldCheck className="h-4 w-4 text-indigo-600" />
          Enter 6-Digit Verification OTP
        </div>
        <p className="mt-1 text-xs text-slate-600">
          We sent a valid 6-digit code via{" "}
          <span className="font-semibold">{challenge.delivery_channel}</span> to{" "}
          <span className="font-semibold text-slate-900">{challenge.masked_target}</span>.
        </p>
        <p className="mt-1 text-xs text-slate-500">
          {secondsLeft > 0 ? (
            <>Code expires in <span className="font-semibold text-slate-800">{formatTimer(secondsLeft)}</span></>
          ) : (
            <span className="font-semibold text-rose-600">Code expired. Please request a new one.</span>
          )}
        </p>
      </div>

      {challenge.dev_otp && (
        <div className="flex items-center justify-between rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <div>
            <span className="font-semibold">Dev Mode OTP:</span>{" "}
            <code className="rounded bg-white px-1.5 py-0.5 font-mono font-bold">{challenge.dev_otp}</code>
          </div>
          <button
            type="button"
            onClick={() => setOtp(challenge.dev_otp || "")}
            className="font-semibold text-indigo-700 hover:underline"
          >
            Auto-fill
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
      {info && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
          {info}
        </div>
      )}

      <form onSubmit={handleVerify} className="space-y-4">
        <div>
          <Label htmlFor="otp_code">6-Digit OTP</Label>
          <div className="relative">
            <KeyRound className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <Input
              id="otp_code"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              placeholder="000000"
              className="pl-9 text-center font-mono text-lg tracking-[0.35em]"
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
            />
          </div>
        </div>

        <Button type="submit" className="w-full" disabled={verifying || secondsLeft === 0 || otp.length !== 6}>
          {verifying ? "Verifying OTP..." : "Verify & Continue"}
        </Button>
      </form>

      <div className="flex items-center justify-between pt-1 text-xs">
        <span className="text-slate-500">Didn&apos;t receive the code?</span>
        <button
          type="button"
          disabled={cooldown > 0 || resending}
          onClick={handleResend}
          className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:text-indigo-700 disabled:cursor-not-allowed disabled:text-slate-400"
        >
          <RefreshCw className={`h-3 w-3 ${resending ? "animate-spin" : ""}`} />
          {cooldown > 0 ? `Resend in ${cooldown}s` : resending ? "Sending..." : "Resend OTP"}
        </button>
      </div>
    </div>
  );
}

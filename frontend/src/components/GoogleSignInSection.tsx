"use client";

import { useEffect, useRef, useState } from "react";
import { api, API_BASE, ApiError } from "@/lib/api";
import type { AuthPayload, AuthProvidersConfig, OTPChallengeResponse } from "@/types/api";
import { Button, Input, Label } from "@/components/ui/primitives";

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (config: {
            client_id: string;
            callback: (response: { credential?: string }) => void;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: {
              theme?: string;
              size?: string;
              width?: number;
              text?: string;
              shape?: string;
            }
          ) => void;
        };
      };
    };
  }
}

export function GoogleSignInSection({
  onOtpChallenge,
  onAuthenticated,
  onError,
}: {
  onOtpChallenge: (challenge: OTPChallengeResponse) => void;
  onAuthenticated: (auth: AuthPayload) => void;
  onError: (message: string) => void;
}) {
  const [providers, setProviders] = useState<AuthProvidersConfig | null>(null);
  const [loadingProviders, setLoadingProviders] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [devPromptOpen, setDevPromptOpen] = useState(false);
  const [devEmail, setDevEmail] = useState("priya@gmail.com");
  const [devName, setDevName] = useState("Priya Sharma");
  const googleBtnRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let active = true;
    api
      .authProviders()
      .then((res) => {
        if (active) setProviders(res.data);
      })
      .catch(() => {
        if (active) setProviders(null);
      })
      .finally(() => {
        if (active) setLoadingProviders(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleGoogleResponse = async (idToken: string) => {
    setSubmitting(true);
    try {
      const res = await api.googleLogin({ id_token: idToken });
      if ("otp_required" in res.data && res.data.otp_required) {
        onOtpChallenge(res.data as OTPChallengeResponse);
      } else {
        onAuthenticated(res.data as AuthPayload);
      }
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "Google Sign-In failed.");
    } finally {
      setSubmitting(false);
    }
  };

  useEffect(() => {
    if (providers?.google_oauth_unified) return;
    if (!providers?.google_enabled || !providers.google_client_id) return;
    const clientId = providers.google_client_id;

    const initButton = () => {
      if (!window.google?.accounts?.id || !googleBtnRef.current) return;
      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: (resp) => {
          if (resp.credential) {
            void handleGoogleResponse(resp.credential);
          } else {
            onError("Google did not return an identity credential.");
          }
        },
      });
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: "outline",
        size: "large",
        width: 360,
        text: "continue_with",
        shape: "rectangular",
      });
    };

    if (window.google?.accounts?.id) {
      initButton();
      return;
    }

    const existing = document.querySelector<HTMLScriptElement>('script[src="https://accounts.google.com/gsi/client"]');
    if (existing) {
      existing.addEventListener("load", initButton);
      return () => existing.removeEventListener("load", initButton);
    }

    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = initButton;
    document.head.appendChild(script);
    return () => {
      script.onload = null;
    };
  }, [providers?.google_enabled, providers?.google_client_id]);

  const handleDevGoogleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await api.googleLogin({
        dev_email: devEmail.trim(),
        dev_name: devName.trim() || undefined,
      });
      if ("otp_required" in res.data && res.data.otp_required) {
        onOtpChallenge(res.data as OTPChallengeResponse);
      } else {
        onAuthenticated(res.data as AuthPayload);
      }
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "Google Sign-In failed.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingProviders) {
    return (
      <div className="h-10 w-full animate-pulse rounded-lg bg-slate-100" />
    );
  }

  if (!providers?.google_enabled && !providers?.dev_mock_enabled) {
    return null;
  }

  return (
    <div className="space-y-3">
      {providers?.google_oauth_unified ? (
        <div>
          <Button
            type="button"
            variant="outline"
            className="w-full justify-center gap-2.5 bg-white py-2.5 text-ink"
            onClick={() => {
              setSubmitting(true);
              window.location.href = `${API_BASE}/auth/google/start`;
            }}
            disabled={submitting}
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
              <path
                fill="#4285F4"
                d="M23.745 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-8.97z"
              />
              <path
                fill="#34A853"
                d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24z"
              />
              <path
                fill="#FBBC05"
                d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14z"
              />
              <path
                fill="#EA4335"
                d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96z"
              />
            </svg>
            {submitting ? "Redirecting to Google..." : "Continue with Google"}
          </Button>
          <p className="mt-1.5 text-center text-[11px] text-slate-500">
            Signs you in &amp; lets CreatorPay send nudges directly from your Gmail.
          </p>
        </div>
      ) : providers?.google_enabled && providers.google_client_id ? (
        <div className="flex flex-col items-center">
          <div ref={googleBtnRef} className="flex min-h-[42px] w-full justify-center" />
          {submitting && <p className="mt-1.5 text-xs text-slate-500">Verifying Google account...</p>}
        </div>
      ) : (
        <div>
          <Button
            type="button"
            variant="outline"
            className="w-full justify-center gap-2.5 border-slate-300 bg-white py-2.5 text-slate-700 hover:bg-slate-50"
            disabled={submitting || !providers?.dev_mock_enabled}
            onClick={() => setDevPromptOpen((v) => !v)}
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
              <path
                fill="#4285F4"
                d="M23.745 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-8.97z"
              />
              <path
                fill="#34A853"
                d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24z"
              />
              <path
                fill="#FBBC05"
                d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14z"
              />
              <path
                fill="#EA4335"
                d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96z"
              />
            </svg>
            Continue with Google
          </Button>

          {devPromptOpen && providers?.dev_mock_enabled && (
            <form
              onSubmit={handleDevGoogleSubmit}
              className="mt-3 space-y-2.5 rounded-xl border border-indigo-100 bg-indigo-50/50 p-3.5"
            >
              <p className="text-[11px] font-medium text-indigo-800">
                Enter your Google email to continue. You&apos;ll verify a 6-digit OTP next.
              </p>
              <div>
                <Label htmlFor="dev_google_email">Google Email</Label>
                <Input
                  id="dev_google_email"
                  type="email"
                  required
                  value={devEmail}
                  onChange={(e) => setDevEmail(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="dev_google_name">Display Name</Label>
                <Input
                  id="dev_google_name"
                  required
                  value={devName}
                  onChange={(e) => setDevName(e.target.value)}
                />
              </div>
              <Button type="submit" size="sm" className="w-full" disabled={submitting}>
                {submitting ? "Sending OTP..." : "Verify Google Account & Send OTP"}
              </Button>
            </form>
          )}
        </div>
      )}
    </div>
  );
}

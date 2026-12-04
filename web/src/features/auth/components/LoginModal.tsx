"use client";

import { useEffect, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Eye, EyeOff, Lock, Mail, ShieldCheck, TriangleAlert, X } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { PublicLanguageSwitcher } from "@/features/landing";
import { useAuth } from "@/context/AuthContext";
import { apiLogin, apiVerify2FA } from "@/lib/api";
import "@/features/auth/login-modal.css";

interface LoginModalProps {
  isOpen: boolean;
  onClose: () => void;
  initialEmail?: string;
}

type Step = "credentials" | "otp" | "success";

const OTP_LENGTH = 6;
/** Time the success state stays on screen before redirecting. */
const REDIRECT_DELAY_MS = 1600;

/** Yellow particles for the success burst: fixed positions so renders stay stable. */
const BURST = Array.from({ length: 14 }, (_, index) => {
  const angle = (index / 14) * Math.PI * 2;
  const radius = 110 + ((index * 37) % 40);
  return {
    dx: Math.round(Math.cos(angle) * radius),
    dy: Math.round(Math.sin(angle) * radius * 0.7),
    delay: (index % 4) * 40,
    color: index % 3 ? "#FDD402" : "#FEE566",
  };
});

export default function LoginModal({ isOpen, onClose, initialEmail = "" }: LoginModalProps) {
  const { t, locale } = useTranslation();
  const { login } = useAuth();
  const router = useRouter();

  const [step, setStep] = useState<Step>("credentials");
  const [email, setEmail] = useState(initialEmail);
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [sessionToken, setSessionToken] = useState("");
  const [devCode, setDevCode] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [otpFocused, setOtpFocused] = useState(false);
  const [otpVerified, setOtpVerified] = useState(false);
  const [shakeKey, setShakeKey] = useState(0);
  const [redirectTarget, setRedirectTarget] = useState<string | null>(null);
  const otpInputRef = useRef<HTMLInputElement>(null);
  const redirectTimer = useRef<number | null>(null);

  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = "hidden";
      document.body.dataset.overlayOpen = "login";
      if (initialEmail) setEmail(initialEmail);
    } else {
      document.body.style.overflow = "";
      delete document.body.dataset.overlayOpen;
      setStep("credentials");
      setOtp("");
      setSessionToken("");
      setDevCode(null);
      setError("");
      setOtpVerified(false);
      setRedirectTarget(null);
    }
    return () => {
      document.body.style.overflow = "";
      delete document.body.dataset.overlayOpen;
    };
  }, [initialEmail, isOpen]);

  useEffect(() => {
    return () => {
      if (redirectTimer.current !== null) window.clearTimeout(redirectTimer.current);
    };
  }, []);

  const finishLogin = (target: string) => {
    if (redirectTimer.current !== null) {
      window.clearTimeout(redirectTimer.current);
      redirectTimer.current = null;
    }
    onClose();
    router.push(target);
  };

  const handleClose = () => {
    // Closing during the success state still completes the redirect.
    if (step === "success" && redirectTarget) {
      finishLogin(redirectTarget);
      return;
    }
    onClose();
  };

  useEffect(() => {
    if (!isOpen) return;
    const dialog = document.getElementById("login-dialog");
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") handleClose();
      if (event.key !== "Tab" || !dialog) return;
      const nodes = [...dialog.querySelectorAll<HTMLElement>("a, button, input, select, textarea")].filter((node) => !node.hasAttribute("disabled"));
      if (nodes.length === 0) return;
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [handleClose, isOpen]);

  const handleCredentialsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError("");
    try {
      const result = await apiLogin(email, password, locale);
      setSessionToken(result.sessionToken);
      setDevCode(result.dev_code ?? null);
      setOtp("");
      setOtpVerified(false);
      setStep("otp");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error");
    } finally {
      setIsLoading(false);
    }
  };

  const handleOtpSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError("");
    try {
      const result = await apiVerify2FA(sessionToken, otp, locale);
      login(result.user);
      const target =
        result.user.userType === "client"
          ? "/platform/customer-kpi/inbound"
          : "/platform";
      setOtpVerified(true);
      setRedirectTarget(target);
      // Short pause so the verified boxes are visible, then the success state, then redirect.
      window.setTimeout(() => setStep("success"), 450);
      redirectTimer.current = window.setTimeout(() => finishLogin(target), 450 + REDIRECT_DELAY_MS);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error");
      setShakeKey((value) => value + 1);
    } finally {
      setIsLoading(false);
    }
  };

  if (!isOpen || typeof document === "undefined") return null;

  const otpState = otpVerified ? "ok" : isLoading ? "verifying" : error ? "error" : "idle";
  const activeIndex = Math.min(otp.length, OTP_LENGTH - 1);
  const cardState = step === "success" ? "success" : "idle";

  return createPortal(
    <>
    <div className="fixed inset-0 z-[70] bg-cabina-t1" aria-hidden />
    <div
      id="login-dialog"
      className="fixed inset-0 z-[100] grid min-h-dvh grid-cols-1 overflow-x-hidden overflow-y-auto overscroll-contain bg-transparent min-[861px]:grid-cols-[1.2fr_1fr]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="login-modal-title"
    >
      <div
        id="acceso"
        data-scene-hold
        data-landing-scene="hero"
        className="relative hidden min-h-full overflow-hidden min-[861px]:block"
        aria-hidden="true"
      >
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(closest-side,rgba(253,212,2,0.14),transparent)]" />
        <div className="absolute inset-x-0 bottom-[18%] z-[1] px-8 text-center text-grafito-d1">
          <h2 className="mx-auto max-w-[16ch] font-display text-[clamp(26px,2.6vw,38px)] font-semibold leading-[1.1] tracking-[-0.02em]">
            {t("login.headline")}
          </h2>
          <p className="mx-auto mt-3 max-w-md text-sm text-grafito-d2">{t("login.tag")}</p>
        </div>
      </div>
      <div className="qct-login-panel relative flex min-h-dvh flex-col items-center bg-series-stripe-strong px-6 text-scrim">
        <div className="absolute right-4 top-4 z-[2] flex h-[52px] items-center gap-1 rounded-[14px] bg-cabina-t1 px-1.5 text-grafito-d1 shadow-[0_14px_30px_-14px_rgba(0,0,0,0.5)]">
          <button
            type="button"
            onClick={handleClose}
            className="inline-flex h-10 items-center gap-1.5 rounded-[10px] px-3 text-sm font-medium text-grafito-d2 hover:bg-grafito-ink2 hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
          >
            <X className="h-4 w-4" aria-hidden />
            {t("login.backHome")}
          </button>
          <PublicLanguageSwitcher />
        </div>
      <div
        key={shakeKey}
        className="qct-login-card relative z-10 my-auto w-full max-w-[440px] shrink-0 px-6 pb-6 pt-8 sm:px-9"
        data-state={cardState}
        data-shake={shakeKey > 0 && step === "otp" && Boolean(error)}
      >
        <div className="mb-7 flex justify-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/images/landing/logo-oscuro.png" alt="Quick" className="h-[30px] w-auto" />
        </div>

        {step === "success" ? (
          <div className="qct-login-view relative text-center" aria-live="polite">
            <div className="qct-login-burst" aria-hidden>
              {BURST.map((particle, index) => (
                <i
                  key={index}
                  style={
                    {
                      "--dx": `${particle.dx}px`,
                      "--dy": `${particle.dy}px`,
                      animationDelay: `${particle.delay}ms`,
                      background: particle.color,
                    } as CSSProperties
                  }
                />
              ))}
            </div>
            <div className="qct-login-check mt-2">
              <svg viewBox="0 0 24 24" className="h-[30px] w-[30px]" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M5 12.5l4.5 4.5L19 7.5" />
              </svg>
              <span className="qct-login-ring" aria-hidden />
              <span className="qct-login-ring" aria-hidden />
            </div>
            <h2 id="login-modal-title" className="mt-6 font-display text-2xl font-bold text-scrim">
              {t("login.successTitle")}
            </h2>
            <p className="mt-2 text-sm text-access-label">
              {t("login.successBody").replace("{email}", email)}
            </p>
            <div
              className="qct-login-progress mt-5"
              style={{ "--qct-login-redirect": `${REDIRECT_DELAY_MS}ms` } as CSSProperties}
            >
              <span />
            </div>
            <p className="mt-2 text-xs text-bar-muted">{t("login.redirecting")}</p>
          </div>
        ) : (
          <div key={step} className="qct-login-view">
            <div className="mb-7 text-center">
              <div className="qct-login-tile mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-quick-yellow">
                {step === "credentials" ? (
                  <Lock className="h-7 w-7 text-quick-black" />
                ) : (
                  <>
                    <ShieldCheck className="h-7 w-7 text-quick-black" />
                    <span className="qct-login-ring" aria-hidden />
                    <span className="qct-login-ring" aria-hidden />
                  </>
                )}
              </div>
              <h2 id="login-modal-title" className="font-display text-2xl font-bold text-scrim">
                {step === "credentials" ? t("login.title") : t("login.otpTitle")}
              </h2>
              <p className="mt-2 text-sm text-access-label">
                {step === "credentials" ? t("login.subtitle") : t("login.otpSubtitle")}
              </p>
              {step === "otp" && email ? (
                <p className="mt-0.5 text-sm font-semibold text-scrim">{email}</p>
              ) : null}
            </div>

            {error && (
              <div
                className="mb-4 flex items-start gap-2 rounded-[10px] border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400"
                role="alert"
              >
                <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                {error}
              </div>
            )}

            {step === "credentials" ? (
              <form onSubmit={handleCredentialsSubmit} className="space-y-5">
                <div>
                  <label htmlFor="login-email" className="mb-2 block text-sm font-medium text-access-label">
                    {t("login.email")}
                  </label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-bar-muted" />
                    <input
                      id="login-email"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder={t("login.emailPlaceholder")}
                      required
                      autoComplete="username"
                      className="qct-login-input py-3 pl-11 pr-4"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="login-password" className="mb-2 block text-sm font-medium text-access-label">
                    {t("login.password")}
                  </label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-bar-muted" />
                    <input
                      id="login-password"
                      type={showPassword ? "text" : "password"}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      required
                      autoComplete="current-password"
                      className="qct-login-input py-3 pl-11 pr-12"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      aria-label={showPassword ? t("login.hidePassword") : t("login.showPassword")}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-[#141414]/45 hover:text-scrim focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
                    >
                      {showPassword ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
                    </button>
                  </div>
                  <div className="mt-2 text-right">
                    <Link
                      href={
                        email.trim()
                          ? `/auth/setup-password?email=${encodeURIComponent(email.trim())}`
                          : "/auth/setup-password"
                      }
                      onClick={onClose}
                      className="text-xs font-medium text-scrim underline decoration-cabina-y underline-offset-4"
                    >
                      {t("login.setupPassword")}
                    </Link>
                  </div>
                </div>

                <button type="submit" disabled={isLoading} className="qct-login-primary">
                  {isLoading ? (
                    <>
                      <span className="qct-login-spinner" aria-hidden />
                      {t("login.verifying")}
                    </>
                  ) : (
                    t("login.submit")
                  )}
                </button>
              </form>
            ) : (
              <form onSubmit={handleOtpSubmit} className="space-y-5">
                {devCode && (
                  <div className="rounded-[10px] border border-quick-yellow/40 bg-access-field px-4 py-3 text-sm text-quick-yellow">
                    Dev mode — code: <strong>{devCode}</strong>
                  </div>
                )}

                <div>
                  <label htmlFor="login-otp" className="sr-only">
                    {t("login.otpCode")}
                  </label>
                  <div
                    className="qct-login-otp"
                    data-state={otpState}
                    data-focused={otpFocused && !isLoading && !otpVerified}
                    onClick={() => otpInputRef.current?.focus()}
                  >
                    {Array.from({ length: OTP_LENGTH }, (_, index) => (
                      <div
                        key={index}
                        className="qct-login-box"
                        data-filled={index < otp.length}
                        data-active={index === activeIndex && otp.length < OTP_LENGTH}
                        style={otpVerified ? { transitionDelay: `${index * 50}ms` } : undefined}
                        aria-hidden
                      >
                        {otp[index] ? <span key={`${index}-${otp[index]}`}>{otp[index]}</span> : null}
                      </div>
                    ))}
                    <input
                      ref={otpInputRef}
                      id="login-otp"
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      maxLength={OTP_LENGTH}
                      value={otp}
                      onChange={(e) => {
                        setOtp(e.target.value.replace(/\D/g, "").slice(0, OTP_LENGTH));
                        if (error) setError("");
                      }}
                      onFocus={() => setOtpFocused(true)}
                      onBlur={() => setOtpFocused(false)}
                      disabled={isLoading || otpVerified}
                      required
                      autoFocus
                      className="qct-login-otp-input"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={isLoading || otpVerified || otp.length !== OTP_LENGTH}
                  className="qct-login-primary"
                >
                  {isLoading ? (
                    <>
                      <span className="qct-login-spinner" aria-hidden />
                      {t("login.otpChecking")}
                    </>
                  ) : (
                    t("login.otpSubmit")
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setStep("credentials");
                    setOtp("");
                    setError("");
                  }}
                  disabled={isLoading || otpVerified}
                  className="qct-login-secondary"
                >
                  <ArrowLeft className="h-4 w-4" />
                  {t("login.back")}
                </button>
              </form>
            )}

            <p className="mt-4 flex items-center justify-center gap-2 text-center text-xs text-[#141414]/45">{t("login.codeNote")}</p>
            <p className="mt-2 text-center text-xs text-[#141414]/40">{t("login.restricted")}</p>
          </div>
        )}
      </div>
      </div>
    </div>
    </>,
    document.body,
  );
}

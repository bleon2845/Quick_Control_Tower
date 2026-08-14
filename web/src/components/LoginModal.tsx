"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Eye, EyeOff, Lock, Mail, ShieldCheck, X } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";
import { apiLogin, apiVerify2FA } from "@/lib/api";

interface LoginModalProps {
  isOpen: boolean;
  onClose: () => void;
  initialEmail?: string;
}

type Step = "credentials" | "otp";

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

  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = "hidden";
      if (initialEmail) setEmail(initialEmail);
    } else {
      document.body.style.overflow = "";
      setStep("credentials");
      setOtp("");
      setSessionToken("");
      setDevCode(null);
      setError("");
    }
    return () => {
      document.body.style.overflow = "";
    };
  }, [initialEmail, isOpen]);

  const handleCredentialsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError("");
    try {
      const result = await apiLogin(email, password, locale);
      setSessionToken(result.sessionToken);
      setDevCode(result.dev_code ?? null);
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
      onClose();
      const target =
        result.user.userType === "client"
          ? "/platform/customer-kpi/inbound"
          : "/platform";
      router.push(target);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error");
    } finally {
      setIsLoading(false);
    }
  };

  if (!isOpen || typeof document === "undefined") return null;

  return createPortal(
    <div
      className="fixed inset-0 z-[9999] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
    >
      <div
        className="absolute inset-0 bg-black/75 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden
      />

      <div className="relative z-10 w-full max-w-md animate-slide-up rounded-2xl border border-quick-yellow/20 bg-quick-gray-dark p-8 shadow-2xl shadow-quick-yellow/10">
        <button
          type="button"
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1 text-quick-gray-light transition-colors hover:bg-white/10 hover:text-white"
          aria-label={t("login.close")}
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-xl bg-quick-yellow">
            {step === "credentials" ? (
              <Lock className="h-7 w-7 text-quick-black" />
            ) : (
              <ShieldCheck className="h-7 w-7 text-quick-black" />
            )}
          </div>
          <h2 className="font-display text-2xl font-bold text-white">
            {step === "credentials" ? t("login.title") : t("login.otpTitle")}
          </h2>
          <p className="mt-2 text-sm text-quick-gray-light">
            {step === "credentials" ? t("login.subtitle") : t("login.otpSubtitle")}
          </p>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}

        {step === "credentials" ? (
          <form onSubmit={handleCredentialsSubmit} className="space-y-5">
            <div>
              <label htmlFor="login-email" className="mb-2 block text-sm font-medium text-quick-gray-light">
                {t("login.email")}
              </label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-quick-gray-light" />
                <input
                  id="login-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder={t("login.emailPlaceholder")}
                  required
                  autoComplete="username"
                  className="w-full rounded-lg border border-white/10 bg-quick-black py-3 pl-11 pr-4 text-white placeholder:text-quick-gray-light/50 focus:border-quick-yellow focus:outline-none focus:ring-1 focus:ring-quick-yellow"
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="mb-2 block text-sm font-medium text-quick-gray-light">
                {t("login.password")}
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-quick-gray-light" />
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  autoComplete="current-password"
                  className="w-full rounded-lg border border-white/10 bg-quick-black py-3 pl-11 pr-12 text-white placeholder:text-quick-gray-light/50 focus:border-quick-yellow focus:outline-none focus:ring-1 focus:ring-quick-yellow"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-quick-gray-light hover:text-white"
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
                  className="text-xs font-medium text-quick-yellow transition-colors hover:text-white"
                >
                  {t("login.setupPassword")}
                </Link>
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="btn-primary w-full disabled:cursor-not-allowed disabled:opacity-70"
            >
              {isLoading ? t("login.verifying") : t("login.submit")}
            </button>
          </form>
        ) : (
          <form onSubmit={handleOtpSubmit} className="space-y-5">
            {devCode && (
              <div className="rounded-lg border border-quick-yellow/40 bg-quick-black px-4 py-3 text-sm text-quick-yellow">
                Dev mode — code: <strong>{devCode}</strong>
              </div>
            )}
            <div>
              <label htmlFor="login-otp" className="mb-2 block text-sm font-medium text-quick-gray-light">
                {t("login.otpCode")}
              </label>
              <input
                id="login-otp"
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                placeholder="000000"
                required
                autoFocus
                className="w-full rounded-lg border border-white/10 bg-quick-black py-3 text-center font-mono text-2xl tracking-[0.5em] text-white placeholder:text-quick-gray-light/30 focus:border-quick-yellow focus:outline-none focus:ring-1 focus:ring-quick-yellow"
              />
            </div>

            <button
              type="submit"
              disabled={isLoading || otp.length !== 6}
              className="btn-primary w-full disabled:cursor-not-allowed disabled:opacity-70"
            >
              {isLoading ? t("login.otpChecking") : t("login.otpSubmit")}
            </button>

            <button
              type="button"
              onClick={() => {
                setStep("credentials");
                setOtp("");
                setError("");
              }}
              className="btn-secondary w-full"
            >
              <ArrowLeft className="h-4 w-4" />
              {t("login.back")}
            </button>
          </form>
        )}

        <p className="mt-6 text-center text-xs text-quick-gray-light">{t("login.restricted")}</p>
      </div>
    </div>,
    document.body,
  );
}

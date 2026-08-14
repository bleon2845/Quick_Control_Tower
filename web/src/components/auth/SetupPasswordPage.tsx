"use client";

import { FormEvent, Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Eye, EyeOff, KeyRound, LayoutDashboard, Lock, Mail, ShieldCheck } from "lucide-react";
import LanguageSwitcher from "@/components/LanguageSwitcher";
import LoginModal from "@/components/LoginModal";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiSetupPassword } from "@/lib/api";

function SetupPasswordForm() {
  const { t } = useTranslation();
  const searchParams = useSearchParams();
  const emailFromQuery = searchParams.get("email") ?? "";

  const [email, setEmail] = useState(emailFromQuery);
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);

  useEffect(() => {
    if (emailFromQuery) setEmail(emailFromQuery);
  }, [emailFromQuery]);

  const clientError = useMemo(() => {
    if (newPassword && newPassword.length < 8) return t("setupPassword.tooShort");
    if (confirmPassword && newPassword !== confirmPassword) return t("setupPassword.mismatch");
    return "";
  }, [confirmPassword, newPassword, t]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (clientError) {
      setError(clientError);
      return;
    }
    setIsLoading(true);
    setError("");
    try {
      await apiSetupPassword({
        email: email.trim(),
        code: code.trim(),
        newPassword,
        confirmPassword,
      });
      setSuccess(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      <div className="relative z-10 w-full max-w-md rounded-2xl border border-quick-yellow/20 bg-quick-gray-dark p-8 shadow-2xl shadow-quick-yellow/10">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-xl bg-quick-yellow">
            {success ? (
              <ShieldCheck className="h-7 w-7 text-quick-black" />
            ) : (
              <KeyRound className="h-7 w-7 text-quick-black" />
            )}
          </div>
          <h1 className="font-display text-2xl font-bold text-white">
            {success ? t("setupPassword.successTitle") : t("setupPassword.title")}
          </h1>
          <p className="mt-2 text-sm text-quick-gray-light">
            {success ? t("setupPassword.successBody") : t("setupPassword.subtitle")}
          </p>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}

        {success ? (
          <button type="button" onClick={() => setLoginOpen(true)} className="btn-primary w-full">
            {t("setupPassword.goToLogin")}
          </button>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="setup-email" className="mb-2 block text-sm font-medium text-quick-gray-light">
                {t("setupPassword.email")}
              </label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-quick-gray-light" />
                <input
                  id="setup-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder={t("setupPassword.emailPlaceholder")}
                  required
                  autoComplete="username"
                  className="w-full rounded-lg border border-white/10 bg-quick-black py-3 pl-11 pr-4 text-white placeholder:text-quick-gray-light/50 focus:border-quick-yellow focus:outline-none focus:ring-1 focus:ring-quick-yellow"
                />
              </div>
            </div>

            <div>
              <label htmlFor="setup-code" className="mb-2 block text-sm font-medium text-quick-gray-light">
                {t("setupPassword.code")}
              </label>
              <input
                id="setup-code"
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                placeholder={t("setupPassword.codePlaceholder")}
                required
                autoComplete="one-time-code"
                className="w-full rounded-lg border border-white/10 bg-quick-black py-3 text-center font-mono text-2xl tracking-[0.5em] text-white placeholder:text-quick-gray-light/30 focus:border-quick-yellow focus:outline-none focus:ring-1 focus:ring-quick-yellow"
              />
            </div>

            <div>
              <label htmlFor="setup-password" className="mb-2 block text-sm font-medium text-quick-gray-light">
                {t("setupPassword.newPassword")}
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-quick-gray-light" />
                <input
                  id="setup-password"
                  type={showPassword ? "text" : "password"}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  minLength={8}
                  autoComplete="new-password"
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
            </div>

            <div>
              <label htmlFor="setup-confirm" className="mb-2 block text-sm font-medium text-quick-gray-light">
                {t("setupPassword.confirmPassword")}
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-quick-gray-light" />
                <input
                  id="setup-confirm"
                  type={showPassword ? "text" : "password"}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  className="w-full rounded-lg border border-white/10 bg-quick-black py-3 pl-11 pr-4 text-white placeholder:text-quick-gray-light/50 focus:border-quick-yellow focus:outline-none focus:ring-1 focus:ring-quick-yellow"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading || code.length !== 6}
              className="btn-primary w-full disabled:cursor-not-allowed disabled:opacity-70"
            >
              {isLoading ? t("setupPassword.submitting") : t("setupPassword.submit")}
            </button>
          </form>
        )}

        <p className="mt-6 text-center text-xs text-quick-gray-light">{t("setupPassword.restricted")}</p>
      </div>

      <LoginModal
        isOpen={loginOpen}
        onClose={() => setLoginOpen(false)}
        initialEmail={email}
      />
    </>
  );
}

export default function SetupPasswordPage() {
  const { t } = useTranslation();

  return (
    <main className="flex min-h-screen flex-col bg-quick-black">
      <header className="flex items-center justify-between border-b border-white/5 px-4 py-4 sm:px-8">
        <Link href="/" className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-quick-yellow">
            <LayoutDashboard className="h-5 w-5 text-quick-black" />
          </div>
          <div className="hidden sm:block">
            <span className="font-display text-lg font-bold tracking-tight text-white">Quick</span>
            <span className="font-display text-lg font-light text-quick-yellow"> Control Tower</span>
          </div>
        </Link>
        <LanguageSwitcher />
      </header>

      <div className="flex flex-1 items-center justify-center p-4">
        <Suspense
          fallback={
            <div className="text-sm text-quick-gray-light">{t("setupPassword.submitting")}</div>
          }
        >
          <SetupPasswordForm />
        </Suspense>
      </div>
    </main>
  );
}

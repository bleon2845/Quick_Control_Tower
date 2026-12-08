"use client";

import type { KeyboardEvent } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { TextField } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type EmailChipsProps = {
  emails: string[];
  draft: string;
  userEmail: string | null;
  error?: string;
  onChangeDraft: (value: string) => void;
  onAdd: () => void;
  onRemove: (email: string) => void;
};

export function EmailChips({
  emails,
  draft,
  userEmail,
  error,
  onChangeDraft,
  onAdd,
  onRemove,
}: EmailChipsProps) {
  const { t } = useTranslation();
  const errorId = error ? "yms-emails-error" : undefined;
  const youKey = userEmail?.trim().toLowerCase() ?? "";

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      event.preventDefault();
      onAdd();
    }
  }

  return (
    <div>
      <p className="mb-2 text-[13px] font-semibold text-cabina-t2">{t("yms.form.emails")}</p>
      {emails.length > 0 ? (
        <div className="mb-2 flex flex-wrap gap-1.5" aria-describedby={errorId}>
          {emails.map((email) => {
            const isYou = youKey.length > 0 && email.trim().toLowerCase() === youKey;
            return (
              <span
                key={email}
                className={`inline-flex max-w-full items-center gap-1.5 rounded-md border px-2 py-1 text-[12px] ${
                  isYou
                    ? "border-cabina-y bg-cabina-y-soft text-cabina-y-ink"
                    : "border-cabina-b2 bg-cabina-s2 text-cabina-t1"
                }`}
              >
                <span className="truncate">{email}</span>
                {isYou ? <span className="shrink-0 font-semibold">{t("yms.form.emailYou")}</span> : null}
                <button
                  type="button"
                  className={`rounded px-1 ${cabinaFocus} ${isYou ? "text-cabina-y-ink" : "text-cabina-t2 hover:text-cabina-t1"}`}
                  aria-label={t("yms.form.removeEmail")}
                  onClick={() => onRemove(email)}
                >
                  ×
                </button>
              </span>
            );
          })}
        </div>
      ) : null}
      <div className="flex gap-2">
        <TextField
          value={draft}
          onChange={(event) => onChangeDraft(event.target.value)}
          onKeyDown={onKeyDown}
          placeholder={t("yms.form.emailPlaceholder")}
          error={Boolean(error)}
          aria-describedby={errorId}
        />
        <Button type="button" variant="secondary" onClick={onAdd}>
          {t("yms.form.addEmail")}
        </Button>
      </div>
      {error ? (
        <p id={errorId} className="mt-1 text-[13px] text-cabina-neg" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

"use client";

import { EmailChips } from "@/features/yms/components/request/EmailChips";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Field, TextArea } from "@/shared/ui/field";

type NotificationsStepProps = {
  emails: string[];
  emailDraft: string;
  userEmail: string | null;
  notes: string;
  emailError?: string;
  onEmailDraft: (value: string) => void;
  onAddEmail: () => void;
  onRemoveEmail: (email: string) => void;
  onNotes: (value: string) => void;
};

export function NotificationsStep({
  emails,
  emailDraft,
  userEmail,
  notes,
  emailError,
  onEmailDraft,
  onAddEmail,
  onRemoveEmail,
  onNotes,
}: NotificationsStepProps) {
  const { t } = useTranslation();

  return (
    <div className="space-y-5">
      <EmailChips
        emails={emails}
        draft={emailDraft}
        userEmail={userEmail}
        error={emailError}
        onChangeDraft={onEmailDraft}
        onAdd={onAddEmail}
        onRemove={onRemoveEmail}
      />
      <Field id="yms-notes" label={t("yms.form.notes")}>
        <TextArea id="yms-notes" value={notes} onChange={(event) => onNotes(event.target.value)} rows={4} />
      </Field>
    </div>
  );
}

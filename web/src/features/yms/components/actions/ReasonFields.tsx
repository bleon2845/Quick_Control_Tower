"use client";

import { useReasonCodes } from "@/features/yms/hooks/useYms";
import { reasonNeedsComment } from "@/features/yms/model/appointment-actions";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Field, TextArea } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type ReasonFieldsProps = {
  action: "reject" | "cancel" | "reschedule" | "mark_no_show" | "revert";
  reasonCode: string;
  comment: string;
  onReasonCode: (value: string) => void;
  onComment: (value: string) => void;
};

export function ReasonFields({
  action,
  reasonCode,
  comment,
  onReasonCode,
  onComment,
}: ReasonFieldsProps) {
  const { t, locale } = useTranslation();
  const query = useReasonCodes(action);
  const commentRequired = reasonNeedsComment(reasonCode);
  const selectClass = `h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`;

  return (
    <div className="space-y-3">
      <Field id={`yms-${action}-reason`} label={t("yms.actions.reason")} required>
        <select
          id={`yms-${action}-reason`}
          value={reasonCode}
          disabled={query.isPending || query.isError}
          onChange={(event) => onReasonCode(event.target.value)}
          className={selectClass}
        >
          <option value="">{t("yms.actions.selectReason")}</option>
          {(query.data ?? []).map((reason) => (
            <option key={reason.code} value={reason.code}>
              {locale === "es" ? reason.label_es : reason.label_en}
            </option>
          ))}
        </select>
      </Field>
      {query.isError ? (
        <p className="text-[13px] text-cabina-neg" role="alert">
          {t("yms.actions.reasonLoadError")}
        </p>
      ) : null}
      {query.isSuccess && query.data.length === 0 ? (
        <p className="text-[13px] text-cabina-t2">{t("yms.actions.noReasons")}</p>
      ) : null}
      <Field
        id={`yms-${action}-comment`}
        label={t("yms.actions.comment")}
        required={commentRequired}
      >
        <TextArea
          id={`yms-${action}-comment`}
          rows={3}
          value={comment}
          onChange={(event) => onComment(event.target.value)}
        />
      </Field>
    </div>
  );
}

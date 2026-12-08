"use client";

import { useState } from "react";
import {
  useCancelAppointment,
  useMarkNoShowAppointment,
  useRejectAppointment,
  useRevertAppointment,
} from "@/features/yms/hooks/useYms";
import { reasonNeedsComment } from "@/features/yms/model/appointment-actions";
import { fillTemplate } from "@/features/yms/model/format";
import type { AppointmentDetail } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Modal } from "@/shared/ui/modal";
import { applyActionError } from "./apply-action-error";
import { ReasonFields } from "./ReasonFields";

export type ReasonDialogAction = "reject" | "cancel" | "mark_no_show" | "revert";

type ReasonDialogProps = {
  action: ReasonDialogAction;
  detail: AppointmentDetail;
  isClient: boolean;
  onClose: () => void;
  onSuccess: () => void;
  onConflict: () => Promise<unknown>;
};

function statusLabel(
  status: string | null | undefined,
  t: (key: string) => string,
): string {
  if (!status) return "—";
  const map: Record<string, string> = {
    requested: t("yms.status.requested"),
    confirmed: t("yms.status.confirmed"),
    arrived: t("yms.status.arrived"),
    at_dock: t("yms.status.atDock"),
    completed: t("yms.status.completed"),
    no_show: t("yms.status.noShow"),
    cancelled: t("yms.status.cancelled"),
    rejected: t("yms.status.rejected"),
  };
  return map[status] ?? status;
}

export function ReasonDialog({
  action,
  detail,
  isClient,
  onClose,
  onSuccess,
  onConflict,
}: ReasonDialogProps) {
  const { t } = useTranslation();
  const rejectMutation = useRejectAppointment(detail.number);
  const cancelMutation = useCancelAppointment(detail.number);
  const noShowMutation = useMarkNoShowAppointment(detail.number);
  const revertMutation = useRevertAppointment(detail.number);
  const mutation =
    action === "reject"
      ? rejectMutation
      : action === "cancel"
        ? cancelMutation
        : action === "mark_no_show"
          ? noShowMutation
          : revertMutation;
  const [reasonCode, setReasonCode] = useState("");
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const commentMissing = reasonNeedsComment(reasonCode) && !comment.trim();

  async function submit() {
    if (!reasonCode || commentMissing) return;
    setError(null);
    try {
      await mutation.mutateAsync({
        version: detail.version,
        reason_code: reasonCode,
        comment: comment.trim() || null,
      });
      onSuccess();
    } catch (caught) {
      await applyActionError({ error: caught, t, setError, onConflict });
    }
  }

  const cancelTitle = isClient
    ? t("yms.actions.cancelRequest")
    : t("yms.actions.cancelAppointment");

  const title =
    action === "reject"
      ? t("yms.actions.rejectTitle")
      : action === "cancel"
        ? cancelTitle
        : action === "mark_no_show"
          ? t("yms.actions.noShowTitle")
          : fillTemplate(t("yms.actions.revertTitle"), {
              status: statusLabel(detail.revert_to, t),
            });

  const confirmLabel =
    action === "reject"
      ? t("yms.actions.rejectConfirm")
      : action === "cancel"
        ? cancelTitle
        : action === "mark_no_show"
          ? t("yms.actions.noShowConfirm")
          : t("yms.actions.revertConfirm");

  const warning =
    action === "revert"
      ? t("yms.actions.revertWarning")
      : t("yms.actions.cannotUndo");

  return (
    <Modal
      open
      title={title}
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
    >
      <div className="space-y-4">
        <p
          className={`rounded-lg border p-3 text-[13px] ${
            action === "revert"
              ? "border-cabina-warn bg-[var(--wash-amber)] text-cabina-warn"
              : "border-cabina-neg bg-[var(--wash-hot)] text-cabina-neg"
          }`}
        >
          {warning}
        </p>
        <ReasonFields
          action={action}
          reasonCode={reasonCode}
          comment={comment}
          onReasonCode={setReasonCode}
          onComment={setComment}
        />
        {commentMissing ? (
          <p className="text-[13px] text-cabina-neg" role="alert">
            {t("yms.actions.commentRequired")}
          </p>
        ) : null}
        {error ? (
          <p className="text-[13px] text-cabina-neg" role="alert">
            {error}
          </p>
        ) : null}
        <div className="flex flex-wrap justify-end gap-2 border-t border-cabina-b1 pt-4">
          <Button variant="secondary" onClick={onClose}>
            {t("yms.actions.closeDialog")}
          </Button>
          <Button
            variant={action === "revert" ? "secondary" : "danger"}
            busy={mutation.isPending}
            disabled={!reasonCode || commentMissing}
            onClick={() => void submit()}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

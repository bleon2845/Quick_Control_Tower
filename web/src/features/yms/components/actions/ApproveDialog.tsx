"use client";

import { useState } from "react";
import {
  useApproveAppointment,
  useDockOptions,
} from "@/features/yms/hooks/useYms";
import type { AppointmentDetail } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextArea } from "@/shared/ui/field";
import { Modal } from "@/shared/ui/modal";
import { applyActionError } from "./apply-action-error";
import { DockOptionsRadio } from "./DockOptionsRadio";

type ApproveDialogProps = {
  detail: AppointmentDetail;
  onClose: () => void;
  onSuccess: () => void;
  onConflict: () => Promise<unknown>;
};

export function ApproveDialog({
  detail,
  onClose,
  onSuccess,
  onConflict,
}: ApproveDialogProps) {
  const { t } = useTranslation();
  const docks = useDockOptions(detail.number);
  const mutation = useApproveAppointment(detail.number);
  const [dockId, setDockId] = useState<number | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    if (dockId == null) return;
    setError(null);
    try {
      await mutation.mutateAsync({
        version: detail.version,
        suggested_dock_id: dockId,
        comment: comment.trim() || null,
      });
      onSuccess();
    } catch (caught) {
      await applyActionError({
        error: caught,
        t,
        setError,
        onConflict,
        onDockBusy: () => docks.refetch(),
      });
    }
  }

  return (
    <Modal
      open
      title={t("yms.actions.approveTitle")}
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
      panelClassName="max-w-xl"
    >
      <div className="space-y-4">
        {docks.isPending ? (
          <p className="text-[13px] text-cabina-t2">{t("yms.actions.loadingDocks")}</p>
        ) : null}
        {docks.isError ? (
          <p className="text-[13px] text-cabina-neg" role="alert">
            {t("yms.actions.dockLoadError")}
          </p>
        ) : null}
        {docks.isSuccess && docks.data.length === 0 ? (
          <p className="text-[13px] text-cabina-t2">{t("yms.actions.noDocks")}</p>
        ) : null}
        {docks.data ? (
          <DockOptionsRadio
            options={docks.data}
            value={dockId}
            preferredId={detail.suggested_dock_id}
            onChange={setDockId}
          />
        ) : null}
        <Field id="yms-approve-comment" label={t("yms.actions.commentOptional")}>
          <TextArea
            id="yms-approve-comment"
            rows={3}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
        </Field>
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
            variant="primary"
            busy={mutation.isPending}
            disabled={dockId == null}
            onClick={() => void submit()}
          >
            {t("yms.actions.approveConfirm")}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

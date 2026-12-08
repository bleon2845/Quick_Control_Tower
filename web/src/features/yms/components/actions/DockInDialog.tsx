"use client";

import { useMemo, useState } from "react";
import {
  useDockInAppointment,
  useDockOptions,
} from "@/features/yms/hooks/useYms";
import { fillTemplate, formatSiteTime } from "@/features/yms/model/format";
import type { AppointmentDetail } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextArea } from "@/shared/ui/field";
import { Modal } from "@/shared/ui/modal";
import { applyActionError } from "./apply-action-error";
import { DockOptionsRadio } from "./DockOptionsRadio";

type DockInDialogProps = {
  detail: AppointmentDetail;
  onClose: () => void;
  onSuccess: () => void;
  onConflict: () => Promise<unknown>;
};

export function DockInDialog({
  detail,
  onClose,
  onSuccess,
  onConflict,
}: DockInDialogProps) {
  const { t, locale } = useTranslation();
  const docks = useDockOptions(detail.number, { purpose: "dock_in" });
  const mutation = useDockInAppointment(detail.number);
  const [dockId, setDockId] = useState<number | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);

  const selected = useMemo(
    () => docks.data?.find((option) => option.dock_id === dockId) ?? null,
    [dockId, docks.data],
  );

  async function submit() {
    if (dockId == null) return;
    setError(null);
    try {
      await mutation.mutateAsync({
        version: detail.version,
        dock_id: dockId,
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
      title={t("yms.actions.dockInTitle")}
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

        {selected?.next_reserved ? (
          <p className="rounded-lg border border-cabina-b2 bg-cabina-s2 p-3 text-[13px] text-cabina-t2">
            {fillTemplate(t("yms.actions.nextReservedNote"), {
              number: selected.next_reserved.number,
              time: formatSiteTime(
                selected.next_reserved.start_at,
                detail.site_timezone,
                locale,
              ),
            })}
          </p>
        ) : null}

        <Field id="yms-dockin-comment" label={t("yms.actions.commentOptional")}>
          <TextArea
            id="yms-dockin-comment"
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
            {t("yms.actions.dockInConfirm")}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

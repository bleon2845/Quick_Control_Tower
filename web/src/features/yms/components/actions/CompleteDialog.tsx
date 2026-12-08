"use client";

import { useEffect, useState } from "react";
import { useCompleteAppointment } from "@/features/yms/hooks/useYms";
import { fillTemplate, formatSiteTime } from "@/features/yms/model/format";
import type { AppointmentDetail } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextArea } from "@/shared/ui/field";
import { Modal } from "@/shared/ui/modal";
import { applyActionError } from "./apply-action-error";

type CompleteDialogProps = {
  detail: AppointmentDetail;
  dockCode?: string | null;
  onClose: () => void;
  onSuccess: () => void;
  onConflict: () => Promise<unknown>;
};

function minutesBetween(fromIso: string | null, nowMs: number): number | null {
  if (!fromIso) return null;
  const started = new Date(fromIso).getTime();
  if (!Number.isFinite(started)) return null;
  return Math.max(0, Math.floor((nowMs - started) / 60_000));
}

export function CompleteDialog({
  detail,
  dockCode,
  onClose,
  onSuccess,
  onConflict,
}: CompleteDialogProps) {
  const { t, locale } = useTranslation();
  const mutation = useCompleteAppointment(detail.number);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  const minutesInOp = minutesBetween(detail.docked_at, nowMs);
  const dockLabel =
    dockCode ?? (detail.dock_id != null ? String(detail.dock_id) : "—");

  async function submit() {
    setError(null);
    try {
      await mutation.mutateAsync({
        version: detail.version,
        comment: comment.trim() || null,
      });
      onSuccess();
    } catch (caught) {
      await applyActionError({ error: caught, t, setError, onConflict });
    }
  }

  return (
    <Modal
      open
      title={t("yms.actions.completeTitle")}
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
      panelClassName="max-w-xl"
    >
      <div className="space-y-4">
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 rounded-lg border border-cabina-b1 bg-cabina-s2 p-3">
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.detail.dock")}
            </dt>
            <dd className="mt-0.5 font-mono text-[13px] font-semibold text-cabina-t1">
              {dockLabel}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.detail.dockedAt")}
            </dt>
            <dd className="mt-0.5 font-mono text-[13px] tabular-nums text-cabina-t1">
              {detail.docked_at
                ? formatSiteTime(detail.docked_at, detail.site_timezone, locale)
                : "—"}
            </dd>
          </div>
          <div className="col-span-2">
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.actions.timeInOperation")}
            </dt>
            <dd className="mt-0.5 text-[13px] text-cabina-t1">
              {minutesInOp == null
                ? "—"
                : fillTemplate(t("yms.detail.minutes"), { n: minutesInOp })}
            </dd>
          </div>
        </dl>

        <Field id="yms-complete-comment" label={t("yms.actions.commentOptional")}>
          <TextArea
            id="yms-complete-comment"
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
            onClick={() => void submit()}
          >
            {t("yms.actions.completeConfirm")}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

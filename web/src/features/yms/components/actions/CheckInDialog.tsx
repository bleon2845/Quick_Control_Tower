"use client";

import { useEffect, useState } from "react";
import { useCheckInAppointment } from "@/features/yms/hooks/useYms";
import { fillTemplate, formatSiteTime } from "@/features/yms/model/format";
import type { AppointmentDetail } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextArea, TextField } from "@/shared/ui/field";
import { Modal } from "@/shared/ui/modal";
import { applyActionError } from "./apply-action-error";

type CheckInDialogProps = {
  detail: AppointmentDetail;
  onClose: () => void;
  onSuccess: () => void;
  onConflict: () => Promise<unknown>;
};

function normalizePlate(value: string | null | undefined): string {
  return (value ?? "").trim().toUpperCase().replace(/\s+/g, "");
}

function isLateNow(
  startAt: string,
  lateToleranceMinutes: number,
  nowMs: number,
): boolean {
  const deadline =
    new Date(startAt).getTime() + lateToleranceMinutes * 60_000;
  return nowMs > deadline;
}

export function CheckInDialog({
  detail,
  onClose,
  onSuccess,
  onConflict,
}: CheckInDialogProps) {
  const { t, locale } = useTranslation();
  const mutation = useCheckInAppointment(detail.number);
  const [observedPlate, setObservedPlate] = useState("");
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  const lateTolerance = detail.site_late_tolerance_minutes ?? 15;
  const late = isLateNow(detail.start_at, lateTolerance, nowMs);
  const lateMinutes = Math.max(
    0,
    Math.floor((nowMs - new Date(detail.start_at).getTime()) / 60_000),
  );
  const expectedPlate = detail.plate;
  const plateMismatch =
    Boolean(observedPlate.trim()) &&
    Boolean(expectedPlate) &&
    normalizePlate(observedPlate) !== normalizePlate(expectedPlate);

  async function submit() {
    setError(null);
    try {
      await mutation.mutateAsync({
        version: detail.version,
        observed_plate: observedPlate.trim() || null,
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
      title={t("yms.actions.checkInTitle")}
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
      panelClassName="max-w-xl"
    >
      <div className="space-y-4">
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 rounded-lg border border-cabina-b1 bg-cabina-s2 p-3">
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.actions.checkInNumber")}
            </dt>
            <dd className="mt-0.5 font-mono text-[13px] font-semibold text-cabina-t1">
              {detail.number}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.detail.client")}
            </dt>
            <dd className="mt-0.5 text-[13px] text-cabina-t1">{detail.client_name}</dd>
          </div>
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.detail.scheduled")}
            </dt>
            <dd className="mt-0.5 font-mono text-[13px] tabular-nums text-cabina-t1">
              {formatSiteTime(detail.start_at, detail.site_timezone, locale)} –{" "}
              {formatSiteTime(detail.end_at, detail.site_timezone, locale)}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.actions.punctuality")}
            </dt>
            <dd className="mt-0.5">
              <span
                className={`inline-block rounded px-1.5 py-0.5 text-[11px] font-semibold ${
                  late
                    ? "bg-[var(--wash-hot)] text-cabina-neg"
                    : "bg-[var(--wash-pos)] text-cabina-pos"
                }`}
              >
                {late
                  ? fillTemplate(t("yms.actions.lateNow"), { n: lateMinutes })
                  : t("yms.actions.onTimeNow")}
              </span>
              <span className="ml-2 text-[12px] text-cabina-t2">
                {fillTemplate(t("yms.actions.lateToleranceHint"), {
                  n: lateTolerance,
                })}
              </span>
            </dd>
          </div>
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.form.plate")}
            </dt>
            <dd className="mt-0.5 font-mono text-[13px] text-cabina-t1">
              {expectedPlate || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-cabina-t3">
              {t("yms.form.driverName")}
            </dt>
            <dd className="mt-0.5 text-[13px] text-cabina-t1">
              {detail.driver_name || "—"}
            </dd>
          </div>
        </dl>

        <Field id="yms-checkin-plate" label={t("yms.actions.observedPlate")}>
          <TextField
            id="yms-checkin-plate"
            value={observedPlate}
            onChange={(event) => setObservedPlate(event.target.value)}
            autoComplete="off"
          />
        </Field>
        {plateMismatch ? (
          <p className="text-[13px] text-cabina-warn" role="status">
            {t("yms.actions.plateMismatch")}
          </p>
        ) : null}

        <Field id="yms-checkin-comment" label={t("yms.actions.commentOptional")}>
          <TextArea
            id="yms-checkin-comment"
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
            {t("yms.actions.checkInConfirm")}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

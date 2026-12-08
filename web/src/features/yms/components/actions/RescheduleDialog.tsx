"use client";

import { useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { TimeChips } from "@/features/yms/components/request/TimeChips";
import {
  useAvailableEnds,
  useAvailableSlots,
  useDockOptions,
  useRescheduleAppointment,
} from "@/features/yms/hooks/useYms";
import { formatSiteTime, siteCalendarDay, todayInSiteZone } from "@/features/yms/model/format";
import { reasonNeedsComment } from "@/features/yms/model/appointment-actions";
import { formatDurationText } from "@/features/yms/model/request-form";
import type { AppointmentDetail } from "@/features/yms/model/types";
import { ymsKeys } from "@/features/yms/query-keys";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextField } from "@/shared/ui/field";
import { Modal } from "@/shared/ui/modal";
import { applyActionError } from "./apply-action-error";
import { DockOptionsRadio } from "./DockOptionsRadio";
import { ReasonFields } from "./ReasonFields";

type RescheduleDialogProps = {
  detail: AppointmentDetail;
  onClose: () => void;
  onSuccess: () => void;
  onConflict: () => Promise<unknown>;
};

function RescheduleDockPicker({
  number,
  startAt,
  durationMinutes,
  currentDockId,
  value,
  onChange,
}: {
  number: string;
  startAt: string;
  durationMinutes: number;
  currentDockId: number | null;
  value: number | null;
  onChange: (dockId: number) => void;
}) {
  const { t } = useTranslation();
  const query = useDockOptions(number, { startAt, durationMinutes });

  useEffect(() => {
    if (value != null || currentDockId == null || !query.data) return;
    const current = query.data.find(
      (option) => option.dock_id === currentDockId && option.available,
    );
    if (current) onChange(current.dock_id);
  }, [currentDockId, onChange, query.data, value]);

  if (query.isPending) {
    return <p className="text-[13px] text-cabina-t2">{t("yms.actions.loadingDocks")}</p>;
  }
  if (query.isError) {
    return (
      <p className="text-[13px] text-cabina-neg" role="alert">
        {t("yms.actions.dockLoadError")}
      </p>
    );
  }
  if (query.data?.length === 0) {
    return <p className="text-[13px] text-cabina-t2">{t("yms.actions.noDocks")}</p>;
  }
  return <DockOptionsRadio options={query.data ?? []} value={value} onChange={onChange} />;
}

export function RescheduleDialog({
  detail,
  onClose,
  onSuccess,
  onConflict,
}: RescheduleDialogProps) {
  const { t, locale } = useTranslation();
  const queryClient = useQueryClient();
  const currentDuration = Math.round(
    (new Date(detail.end_at).getTime() - new Date(detail.start_at).getTime()) / 60_000,
  );
  const [day, setDay] = useState(() =>
    siteCalendarDay(detail.start_at, detail.site_timezone),
  );
  const [startAt, setStartAt] = useState<string | null>(null);
  const [endAt, setEndAt] = useState<string | null>(null);
  const [dockId, setDockId] = useState<number | null>(null);
  const [reasonCode, setReasonCode] = useState("");
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const direction = detail.direction === "outbound" ? "outbound" : "inbound";
  const slots = useAvailableSlots(detail.site_id, day, currentDuration, direction);
  const ends = useAvailableEnds(detail.site_id, day, startAt, direction);
  const mutation = useRescheduleAppointment(detail.number);

  useEffect(() => {
    setStartAt(null);
    setEndAt(null);
    setDockId(null);
  }, [day]);

  useEffect(() => {
    setEndAt(null);
    setDockId(null);
  }, [startAt]);

  const startOptions = useMemo(
    () =>
      (slots.data ?? []).map((slot) => ({
        value: slot.start_at,
        label: formatSiteTime(slot.start_at, detail.site_timezone, locale),
      })),
    [detail.site_timezone, locale, slots.data],
  );
  const endOptions = useMemo(
    () =>
      (ends.data ?? []).map((end) => ({
        value: end,
        label: formatSiteTime(end, detail.site_timezone, locale),
      })),
    [detail.site_timezone, ends.data, locale],
  );
  const durationMinutes =
    startAt && endAt
      ? Math.round((new Date(endAt).getTime() - new Date(startAt).getTime()) / 60_000)
      : null;
  const sameSlot = startAt === detail.start_at && endAt === detail.end_at;
  const commentMissing = reasonNeedsComment(reasonCode) && !comment.trim();
  const dockRequired = detail.status === "confirmed";
  const submitDisabled =
    !startAt ||
    !endAt ||
    !reasonCode ||
    commentMissing ||
    sameSlot ||
    (dockRequired && dockId == null);

  async function submit() {
    if (!startAt || durationMinutes == null || submitDisabled) return;
    setError(null);
    try {
      await mutation.mutateAsync({
        version: detail.version,
        start_at: startAt,
        duration_minutes: durationMinutes,
        reason_code: reasonCode,
        comment: comment.trim() || null,
        suggested_dock_id: dockRequired ? dockId : undefined,
      });
      onSuccess();
    } catch (caught) {
      await applyActionError({
        error: caught,
        t,
        setError,
        onConflict,
        onDockBusy: () =>
          queryClient.invalidateQueries({
            queryKey: ymsKeys.dockOptions(
              detail.number,
              startAt ?? undefined,
              durationMinutes ?? undefined,
            ),
          }),
      });
    }
  }

  return (
    <Modal
      open
      title={t("yms.actions.rescheduleTitle")}
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
      panelClassName="max-w-2xl max-h-[90dvh] overflow-auto"
    >
      <div className="space-y-4">
        <Field id="yms-reschedule-date" label={t("yms.form.date")} required>
          <TextField
            id="yms-reschedule-date"
            type="date"
            min={todayInSiteZone(detail.site_timezone)}
            value={day}
            onChange={(event) => setDay(event.target.value)}
          />
        </Field>
        <TimeChips
          id="yms-reschedule-start"
          label={t("yms.form.startTime")}
          options={startOptions}
          value={startAt}
          status={slots.isPending ? "pending" : slots.isError ? "error" : "success"}
          showLoader={slots.isPending}
          loadingLabel={t("yms.form.loadingSlots")}
          emptyLabel={t("yms.form.noSlots")}
          loadErrorLabel={t("yms.form.timesLoadError")}
          retryLabel={t("yms.retry")}
          onChange={setStartAt}
          onRetry={() => void slots.refetch()}
        />
        {startAt ? (
          <TimeChips
            id="yms-reschedule-end"
            label={t("yms.form.endTime")}
            options={endOptions}
            value={endAt}
            status={ends.isPending ? "pending" : ends.isError ? "error" : "success"}
            showLoader={ends.isPending}
            loadingLabel={t("yms.form.loadingSlots")}
            emptyLabel={t("yms.form.noEnds")}
            loadErrorLabel={t("yms.form.timesLoadError")}
            retryLabel={t("yms.retry")}
            onChange={setEndAt}
            onRetry={() => void ends.refetch()}
          />
        ) : null}
        {durationMinutes != null ? (
          <p className="text-[13px] text-cabina-t2">
            {t("yms.form.duration")}:{" "}
            <span className="font-semibold text-cabina-t1">
              {formatDurationText(durationMinutes)}
            </span>
          </p>
        ) : null}
        {sameSlot ? (
          <p className="text-[13px] text-cabina-neg" role="alert">
            {t("yms.actions.sameSlot")}
          </p>
        ) : null}
        {dockRequired && startAt && durationMinutes != null ? (
          <div className="space-y-2">
            <p className="text-[13px] font-semibold text-cabina-t2">
              {t("yms.actions.selectDock")}
            </p>
            <RescheduleDockPicker
              number={detail.number}
              startAt={startAt}
              durationMinutes={durationMinutes}
              currentDockId={detail.dock_id ?? detail.suggested_dock_id}
              value={dockId}
              onChange={setDockId}
            />
          </div>
        ) : null}
        <ReasonFields
          action="reschedule"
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
            variant="secondary"
            busy={mutation.isPending}
            disabled={submitDisabled}
            onClick={() => void submit()}
          >
            {t("yms.actions.rescheduleConfirm")}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

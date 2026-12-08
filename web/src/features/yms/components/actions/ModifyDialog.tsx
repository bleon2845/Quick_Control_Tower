"use client";

import { useMemo, useState } from "react";
import { EmailChips } from "@/features/yms/components/request/EmailChips";
import { ReferenceChips } from "@/features/yms/components/request/ReferenceChips";
import { useModifyAppointment } from "@/features/yms/hooks/useYms";
import {
  REF_TYPES,
  VEHICLE_TYPES,
  commitDraftEmail,
  commitDraftReference,
  type RefRow,
  type RefTypeId,
} from "@/features/yms/model/request-form";
import type { AppointmentDetail, ModifyAppointmentBody } from "@/features/yms/model/types";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextArea, TextField } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { Modal } from "@/shared/ui/modal";
import { applyActionError } from "./apply-action-error";

type ModifyDialogProps = {
  detail: AppointmentDetail;
  onClose: () => void;
  onSuccess: () => void;
  onConflict: () => Promise<unknown>;
};

function isRefType(value: string): value is RefTypeId {
  return (REF_TYPES as readonly string[]).includes(value);
}

function sameValue(left: unknown, right: unknown): boolean {
  return JSON.stringify(left) === JSON.stringify(right);
}

export function ModifyDialog({
  detail,
  onClose,
  onSuccess,
  onConflict,
}: ModifyDialogProps) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const initialRefs = useMemo(
    () =>
      detail.references
        .filter((ref) => isRefType(ref.type))
        .map((ref) => ({ type: ref.type as RefTypeId, value: ref.value })),
    [detail.references],
  );
  const initialQuantity =
    detail.material_type === "cartons"
      ? detail.expected_cartons
      : detail.expected_pallets;
  const [refs, setRefs] = useState(initialRefs);
  const [draftRef, setDraftRef] = useState<RefRow>({ type: "", value: "" });
  const [emails, setEmails] = useState(detail.notify_emails);
  const [emailDraft, setEmailDraft] = useState("");
  const [carrier, setCarrier] = useState(detail.carrier ?? "");
  const [vehicleType, setVehicleType] = useState(detail.vehicle_type ?? "");
  const [container, setContainer] = useState(detail.container_or_trailer ?? "");
  const [plate, setPlate] = useState(detail.plate ?? "");
  const [driverName, setDriverName] = useState(detail.driver_name ?? "");
  const [driverPhone, setDriverPhone] = useState(detail.driver_phone ?? "");
  const [notes, setNotes] = useState(detail.notes ?? "");
  const [quantity, setQuantity] = useState(
    initialQuantity == null ? "" : String(initialQuantity),
  );
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const mutation = useModifyAppointment(detail.number);
  const selectClass = `h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`;

  const changedBody = useMemo(() => {
    const body: ModifyAppointmentBody = { version: detail.version };
    if (!sameValue(refs, initialRefs)) body.references = refs;
    if (!sameValue(emails, detail.notify_emails)) body.notify_emails = emails;
    if (carrier !== (detail.carrier ?? "")) body.carrier = carrier.trim() || null;
    if (vehicleType !== (detail.vehicle_type ?? "")) {
      body.vehicle_type = vehicleType || null;
    }
    if (container !== (detail.container_or_trailer ?? "")) {
      body.container_or_trailer = container.trim() || null;
    }
    if (plate !== (detail.plate ?? "")) body.plate = plate.trim() || null;
    if (driverName !== (detail.driver_name ?? "")) {
      body.driver_name = driverName.trim() || null;
    }
    if (driverPhone !== (detail.driver_phone ?? "")) {
      body.driver_phone = driverPhone.trim() || null;
    }
    if (notes !== (detail.notes ?? "")) body.notes = notes.trim() || null;
    if (detail.receiving_type === "normal" && detail.material_type) {
      const next = quantity.trim() ? Number(quantity) : null;
      if (next !== initialQuantity) body.quantity = next;
    }
    return body;
  }, [
    carrier,
    container,
    detail,
    driverName,
    driverPhone,
    emails,
    initialQuantity,
    initialRefs,
    notes,
    plate,
    quantity,
    refs,
    vehicleType,
  ]);
  const hasChanges = Object.keys(changedBody).length > 1;
  const quantityInvalid =
    detail.receiving_type === "normal" &&
    (!Number.isInteger(Number(quantity)) || Number(quantity) <= 0);

  function addReference() {
    const result = commitDraftReference(
      refs,
      draftRef,
      t("yms.form.referenceRequired"),
    );
    if (result.error) {
      setFieldError(result.error);
      return;
    }
    setRefs(result.refs);
    setDraftRef(result.draft);
    setFieldError(null);
  }

  function addEmail() {
    const result = commitDraftEmail(emails, emailDraft, t("yms.form.invalidEmail"));
    if (result.error) {
      setFieldError(result.error);
      return;
    }
    setEmails(result.emails);
    setEmailDraft(result.draft);
    setFieldError(null);
  }

  async function submit() {
    if (!hasChanges || quantityInvalid || refs.length === 0) return;
    setError(null);
    try {
      await mutation.mutateAsync(changedBody);
      onSuccess();
    } catch (caught) {
      await applyActionError({ error: caught, t, setError, onConflict });
    }
  }

  return (
    <Modal
      open
      title={t("yms.actions.modifyTitle")}
      closeLabel={t("yms.detail.close")}
      onClose={onClose}
      panelClassName="max-w-2xl max-h-[90dvh] overflow-auto"
    >
      <div className="space-y-5">
        <ReferenceChips
          refs={refs}
          draft={draftRef}
          error={refs.length === 0 ? t("yms.form.referenceRequired") : undefined}
          onChangeDraft={setDraftRef}
          onAdd={addReference}
          onRemove={(index) => setRefs((current) => current.filter((_, i) => i !== index))}
        />
        <div className="grid gap-3 sm:grid-cols-3">
          <Field id="yms-modify-carrier" label={t("yms.form.carrier")}>
            <TextField
              id="yms-modify-carrier"
              value={carrier}
              onChange={(event) => setCarrier(event.target.value)}
            />
          </Field>
          <Field id="yms-modify-vehicle" label={t("yms.form.vehicleType")}>
            <select
              id="yms-modify-vehicle"
              value={vehicleType}
              onChange={(event) => setVehicleType(event.target.value)}
              className={selectClass}
            >
              <option value="">{t("yms.form.selectVehicle")}</option>
              {VEHICLE_TYPES.map((item) => (
                <option key={item.code} value={item.code}>
                  {t(item.labelKey)}
                </option>
              ))}
            </select>
          </Field>
          <Field id="yms-modify-container" label={t("yms.form.container")}>
            <TextField
              id="yms-modify-container"
              value={container}
              onChange={(event) => setContainer(event.target.value)}
            />
          </Field>
          <Field id="yms-modify-driver-name" label={t("yms.form.driverName")}>
            <TextField
              id="yms-modify-driver-name"
              value={driverName}
              onChange={(event) => setDriverName(event.target.value)}
            />
          </Field>
          <Field id="yms-modify-driver-phone" label={t("yms.form.driverPhone")}>
            <TextField
              id="yms-modify-driver-phone"
              value={driverPhone}
              onChange={(event) => setDriverPhone(event.target.value)}
            />
          </Field>
          <Field id="yms-modify-plate" label={t("yms.form.plate")}>
            <TextField
              id="yms-modify-plate"
              value={plate}
              onChange={(event) => setPlate(event.target.value)}
            />
          </Field>
        </div>
        {detail.receiving_type === "normal" ? (
          <Field
            id="yms-modify-quantity"
            label={t("yms.form.quantity")}
            required
            error={quantityInvalid ? t("yms.form.quantityInvalid") : undefined}
          >
            <TextField
              id="yms-modify-quantity"
              inputMode="numeric"
              value={quantity}
              error={quantityInvalid}
              onChange={(event) => setQuantity(event.target.value)}
            />
          </Field>
        ) : null}
        <EmailChips
          emails={emails}
          draft={emailDraft}
          userEmail={user?.email ?? null}
          onChangeDraft={setEmailDraft}
          onAdd={addEmail}
          onRemove={(email) =>
            setEmails((current) => current.filter((item) => item !== email))
          }
        />
        <Field id="yms-modify-notes" label={t("yms.form.notes")}>
          <TextArea
            id="yms-modify-notes"
            rows={4}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
        </Field>
        {fieldError ? (
          <p className="text-[13px] text-cabina-neg" role="alert">
            {fieldError}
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
            disabled={!hasChanges || quantityInvalid || refs.length === 0}
            onClick={() => void submit()}
          >
            {t("yms.actions.modifyConfirm")}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

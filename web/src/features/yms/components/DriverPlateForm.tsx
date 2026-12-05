"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useUpdateDriver } from "@/features/yms/hooks/useYms";
import { YmsApiError, type AppointmentDetail } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextField } from "@/shared/ui/field";

/** Formulario "Conductor y placa": PATCH /yms/appointments/{number}/driver con control de versión. */
export function DriverPlateForm({ detail }: { detail: AppointmentDetail }) {
  const { t } = useTranslation();
  const mutation = useUpdateDriver(detail.number);
  const [driverName, setDriverName] = useState(detail.driver_name ?? "");
  const [driverPhone, setDriverPhone] = useState(detail.driver_phone ?? "");
  const [plate, setPlate] = useState(detail.plate ?? "");
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    setDriverName(detail.driver_name ?? "");
    setDriverPhone(detail.driver_phone ?? "");
    setPlate(detail.plate ?? "");
  }, [detail.number, detail.version, detail.driver_name, detail.driver_phone, detail.plate]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    try {
      await mutation.mutateAsync({
        driver_name: driverName.trim() || null,
        driver_phone: driverPhone.trim() || null,
        plate: plate.trim() || null,
        version: detail.version,
      });
      setMessage({ tone: "ok", text: t("yms.detail.driverSaved") });
    } catch (error) {
      setMessage({
        tone: "error",
        text: error instanceof YmsApiError ? error.detail : t("yms.detail.driverError"),
      });
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <h3 className="text-[13.5px] font-semibold text-cabina-t1">{t("yms.detail.driverFormTitle")}</h3>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field id="yms-detail-driver" label={t("yms.form.driverName")}>
          <TextField id="yms-detail-driver" value={driverName} onChange={(e) => setDriverName(e.target.value)} />
        </Field>
        <Field id="yms-detail-phone" label={t("yms.form.driverPhone")}>
          <TextField id="yms-detail-phone" value={driverPhone} onChange={(e) => setDriverPhone(e.target.value)} />
        </Field>
        <Field id="yms-detail-plate" label={t("yms.form.plate")}>
          <TextField id="yms-detail-plate" value={plate} onChange={(e) => setPlate(e.target.value)} />
        </Field>
      </div>
      {message ? (
        <p
          className={`text-[13px] ${message.tone === "ok" ? "text-cabina-t2" : "text-cabina-neg"}`}
          role={message.tone === "error" ? "alert" : "status"}
        >
          {message.text}
        </p>
      ) : null}
      <Button type="submit" variant="primary" busy={mutation.isPending}>
        {t("yms.detail.driverSave")}
      </Button>
    </form>
  );
}

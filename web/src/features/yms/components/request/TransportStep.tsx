"use client";

import { VEHICLE_TYPES, isVehicleTypeCode } from "@/features/yms/model/request-form";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Field, TextField } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type TransportStepProps = {
  carrier: string;
  vehicleType: string;
  container: string;
  plate: string;
  driverName: string;
  driverPhone: string;
  onCarrier: (value: string) => void;
  onVehicleType: (value: string) => void;
  onContainer: (value: string) => void;
  onPlate: (value: string) => void;
  onDriverName: (value: string) => void;
  onDriverPhone: (value: string) => void;
};

export function TransportStep({
  carrier,
  vehicleType,
  container,
  plate,
  driverName,
  driverPhone,
  onCarrier,
  onVehicleType,
  onContainer,
  onPlate,
  onDriverName,
  onDriverPhone,
}: TransportStepProps) {
  const { t } = useTranslation();
  const selectClass = `h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`;
  const selectValue = isVehicleTypeCode(vehicleType) ? vehicleType : "";

  return (
    <div className="space-y-4">
      <p className="rounded-lg border border-cabina-b1 bg-cabina-s2 px-3 py-2 text-[13px] text-cabina-t2">
        {t("yms.form.transportOptionalNote")}
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field id="yms-carrier" label={t("yms.form.carrier")}>
          <TextField id="yms-carrier" value={carrier} onChange={(event) => onCarrier(event.target.value)} />
        </Field>
        <Field id="yms-vehicle" label={t("yms.form.vehicleType")}>
          <select
            id="yms-vehicle"
            value={selectValue}
            onChange={(event) => onVehicleType(event.target.value)}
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
        <Field id="yms-container" label={t("yms.form.container")}>
          <TextField id="yms-container" value={container} onChange={(event) => onContainer(event.target.value)} />
        </Field>
        <Field id="yms-driver" label={t("yms.form.driverName")}>
          <TextField id="yms-driver" value={driverName} onChange={(event) => onDriverName(event.target.value)} />
        </Field>
        <Field id="yms-phone" label={t("yms.form.driverPhone")}>
          <TextField id="yms-phone" value={driverPhone} onChange={(event) => onDriverPhone(event.target.value)} />
        </Field>
        <Field id="yms-plate" label={t("yms.form.plate")}>
          <TextField id="yms-plate" value={plate} onChange={(event) => onPlate(event.target.value)} />
        </Field>
      </div>
    </div>
  );
}

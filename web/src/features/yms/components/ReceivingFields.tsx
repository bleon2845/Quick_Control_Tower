"use client";

import type { MaterialType, ReceivingType } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Field, TextField } from "@/shared/ui/field";
import { SegmentedControl } from "@/shared/ui/segmented-control";

export type ReceivingValue = {
  receivingType: ReceivingType | "";
  materialType: MaterialType | "";
  quantity: string;
};

type ReceivingFieldsProps = {
  value: ReceivingValue;
  errors: Record<string, string>;
  onChange: (next: ReceivingValue) => void;
};

/** Tipo de recepción; en "Normal" pide material y cantidad, en "Devolución" no. */
export function ReceivingFields({ value, errors, onChange }: ReceivingFieldsProps) {
  const { t } = useTranslation();

  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <Field id="yms-receiving" label={t("yms.form.receivingType")} required error={errors.receiving}>
        <SegmentedControl
          label={t("yms.form.receivingType")}
          value={value.receivingType}
          options={[
            { id: "normal", label: t("yms.form.receivingNormal") },
            { id: "return", label: t("yms.form.receivingReturn") },
          ]}
          onChange={(id) =>
            onChange({
              receivingType: id as ReceivingType,
              materialType: id === "return" ? "" : value.materialType,
              quantity: id === "return" ? "" : value.quantity,
            })
          }
        />
      </Field>
      {value.receivingType === "normal" ? (
        <>
          <Field id="yms-material" label={t("yms.form.materialType")} required error={errors.material}>
            <SegmentedControl
              label={t("yms.form.materialType")}
              value={value.materialType}
              options={[
                { id: "pallets", label: t("yms.form.materialPallets") },
                { id: "cartons", label: t("yms.form.materialCartons") },
              ]}
              onChange={(id) => onChange({ ...value, materialType: id as MaterialType })}
            />
          </Field>
          <Field id="yms-quantity" label={t("yms.form.quantity")} required error={errors.quantity}>
            <TextField
              id="yms-quantity"
              type="number"
              min={1}
              step={1}
              value={value.quantity}
              error={Boolean(errors.quantity)}
              onChange={(event) => onChange({ ...value, quantity: event.target.value })}
            />
          </Field>
        </>
      ) : null}
    </div>
  );
}

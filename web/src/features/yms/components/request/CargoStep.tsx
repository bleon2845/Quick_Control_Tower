"use client";

import { useRef } from "react";
import { ReferenceChips } from "@/features/yms/components/request/ReferenceChips";
import {
  stepQuantity,
  type ReceivingValue,
  type RefRow,
  type RefTypeId,
} from "@/features/yms/model/request-form";
import { handleRadiogroupKeyDown, radiogroupTabIndex } from "@/features/yms/model/radiogroup-keyboard";
import type { MaterialType, ReceivingType } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextField } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { SegmentedControl } from "@/shared/ui/segmented-control";

type CargoStepProps = {
  receiving: ReceivingValue;
  refs: Array<{ type: RefTypeId; value: string }>;
  draftRef: RefRow;
  errors: Record<string, string>;
  onReceiving: (next: ReceivingValue) => void;
  onDraftRef: (next: RefRow) => void;
  onAddRef: () => void;
  onRemoveRef: (index: number) => void;
};

const RECEIVING_OPTIONS = ["normal", "return"] as const;

export function CargoStep({
  receiving,
  refs,
  draftRef,
  errors,
  onReceiving,
  onDraftRef,
  onAddRef,
  onRemoveRef,
}: CargoStepProps) {
  const { t } = useTranslation();
  const radioRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const selectedIndex = RECEIVING_OPTIONS.findIndex((id) => id === receiving.receivingType);

  function setReceivingType(id: ReceivingType) {
    onReceiving({
      receivingType: id,
      materialType: id === "return" ? "" : receiving.materialType,
      quantity: "",
    });
  }

  function bumpQuantity(delta: number) {
    onReceiving({ ...receiving, quantity: stepQuantity(receiving.quantity, delta) });
  }

  const cards = [
    {
      id: "normal" as const,
      title: t("yms.form.receivingNormal"),
      help: t("yms.form.receivingNormalHelp"),
    },
    {
      id: "return" as const,
      title: t("yms.form.receivingReturn"),
      help: t("yms.form.receivingReturnHelp"),
    },
  ];

  return (
    <div className="space-y-5">
      <div>
        <p id="yms-receiving-label" className="mb-2 text-[13px] font-semibold text-cabina-t2">
          {t("yms.form.receivingType")}
          <span className="text-cabina-neg"> *</span>
        </p>
        <div
          role="radiogroup"
          aria-labelledby="yms-receiving-label"
          aria-describedby={errors.receiving ? "yms-receiving-error" : undefined}
          className="grid gap-3 sm:grid-cols-2"
        >
          {cards.map((option, index) => {
            const checked = receiving.receivingType === option.id;
            return (
              <button
                key={option.id}
                ref={(node) => {
                  radioRefs.current[index] = node;
                }}
                type="button"
                role="radio"
                aria-checked={checked}
                tabIndex={radiogroupTabIndex(index, selectedIndex, selectedIndex >= 0)}
                onClick={() => setReceivingType(option.id)}
                onKeyDown={(event) =>
                  handleRadiogroupKeyDown(
                    event,
                    index,
                    cards.length,
                    (next) => radioRefs.current[next]?.focus(),
                    (next) => setReceivingType(cards[next].id),
                  )
                }
                className={`rounded-xl border p-4 text-left transition ${cabinaFocus} ${
                  checked
                    ? "border-cabina-y bg-cabina-y-soft"
                    : "border-cabina-b2 bg-cabina-s1 hover:bg-cabina-s2"
                }`}
              >
                <span className="block text-[14px] font-semibold text-cabina-t1">{option.title}</span>
                <span className="mt-1 block text-[12px] text-cabina-t2">{option.help}</span>
              </button>
            );
          })}
        </div>
        {errors.receiving ? (
          <p id="yms-receiving-error" className="mt-1 text-[13px] text-cabina-neg" role="alert">
            {errors.receiving}
          </p>
        ) : null}
      </div>

      {receiving.receivingType === "normal" ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="yms-material" label={t("yms.form.materialType")} required error={errors.material}>
            <SegmentedControl
              label={t("yms.form.materialType")}
              value={receiving.materialType}
              options={[
                { id: "pallets", label: t("yms.form.materialPallets") },
                { id: "cartons", label: t("yms.form.materialCartons") },
              ]}
              onChange={(id) => onReceiving({ ...receiving, materialType: id as MaterialType })}
            />
          </Field>
          <Field id="yms-quantity" label={t("yms.form.quantity")} required error={errors.quantity}>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                aria-label={t("yms.form.quantityDecrease")}
                disabled={!receiving.quantity.trim() || receiving.quantity.trim() === "1"}
                onClick={() => bumpQuantity(-1)}
              >
                −
              </Button>
              <TextField
                id="yms-quantity"
                inputMode="numeric"
                value={receiving.quantity}
                error={Boolean(errors.quantity)}
                aria-describedby={errors.quantity ? "yms-quantity-error" : undefined}
                onChange={(event) => onReceiving({ ...receiving, quantity: event.target.value })}
                className="text-center"
              />
              <Button
                type="button"
                variant="secondary"
                aria-label={t("yms.form.quantityIncrease")}
                onClick={() => bumpQuantity(1)}
              >
                +
              </Button>
            </div>
          </Field>
        </div>
      ) : null}

      <ReferenceChips
        refs={refs}
        draft={draftRef}
        error={errors.references}
        onChangeDraft={onDraftRef}
        onAdd={onAddRef}
        onRemove={onRemoveRef}
      />
    </div>
  );
}

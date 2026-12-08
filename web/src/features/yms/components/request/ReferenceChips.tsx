"use client";

import type { KeyboardEvent } from "react";
import {
  REF_LABELS,
  REF_TYPES,
  type RefRow,
  type RefTypeId,
} from "@/features/yms/model/request-form";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { TextField } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type ReferenceChipsProps = {
  refs: Array<{ type: RefTypeId; value: string }>;
  draft: RefRow;
  error?: string;
  onChangeDraft: (next: RefRow) => void;
  onAdd: () => void;
  onRemove: (index: number) => void;
};

export function ReferenceChips({
  refs,
  draft,
  error,
  onChangeDraft,
  onAdd,
  onRemove,
}: ReferenceChipsProps) {
  const { t } = useTranslation();
  const errorId = error ? "yms-refs-error" : undefined;
  const selectClass = `h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] ${cabinaFocus}`;

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      event.preventDefault();
      onAdd();
    }
  }

  return (
    <div>
      <p className="mb-2 text-[13px] font-semibold text-cabina-t2">
        {t("yms.form.references")}
        <span className="text-cabina-neg"> *</span>
      </p>
      {refs.length > 0 ? (
        <div className="mb-3 flex flex-wrap gap-1.5" aria-describedby={errorId}>
          {refs.map((row, index) => (
            <span
              key={`${row.type}-${row.value}-${index}`}
              className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-cabina-b2 bg-cabina-s2 px-2 py-1 text-[12px] text-cabina-t1"
            >
              <span className="font-mono font-semibold text-cabina-y-ink">{REF_LABELS[row.type]}</span>
              <span className="truncate">{row.value}</span>
              <button
                type="button"
                className={`rounded px-1 text-cabina-t2 hover:text-cabina-t1 ${cabinaFocus}`}
                aria-label={t("yms.form.removeReference")}
                onClick={() => onRemove(index)}
              >
                ×
              </button>
            </span>
          ))}
        </div>
      ) : null}
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-[140px_1fr_auto]">
        <select
          value={draft.type}
          onChange={(event) =>
            onChangeDraft({ ...draft, type: event.target.value as RefRow["type"] })
          }
          className={selectClass}
          aria-label={t("yms.form.referenceType")}
          aria-describedby={errorId}
        >
          <option value="">{t("yms.form.selectPlaceholder")}</option>
          {REF_TYPES.map((type) => (
            <option key={type} value={type}>
              {REF_LABELS[type]}
            </option>
          ))}
        </select>
        <TextField
          value={draft.value}
          onChange={(event) => onChangeDraft({ ...draft, value: event.target.value })}
          onKeyDown={onKeyDown}
          placeholder={t("yms.form.referenceValue")}
          error={Boolean(error)}
          aria-label={t("yms.form.referenceValue")}
          aria-describedby={errorId}
        />
        <Button type="button" variant="secondary" onClick={onAdd}>
          {t("yms.form.addReference")}
        </Button>
      </div>
      {error ? (
        <p id={errorId} className="mt-1 text-[13px] text-cabina-neg" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

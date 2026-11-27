import type { InputHTMLAttributes, ReactNode, TextareaHTMLAttributes } from "react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type FieldProps = {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  children?: ReactNode;
};

const control =
  "w-full rounded-lg border bg-cabina-s1 px-3 text-[13px] text-cabina-t1 placeholder:text-cabina-t2 read-only:bg-cabina-s2 read-only:text-cabina-t2";

export function Field({ id, label, hint, error, required = false, children }: FieldProps) {
  return (
    <label htmlFor={id} className="block">
      <span className="mb-1 block text-[13px] font-semibold text-cabina-t2">
        {label}
        {required ? <span className="text-cabina-neg"> *</span> : null}
      </span>
      {children}
      {error ? (
        <span className="mt-1 block text-[13px] text-cabina-neg" role="alert">
          {error}
        </span>
      ) : hint ? (
        <span className="mt-1 block text-[12px] text-cabina-t2">{hint}</span>
      ) : null}
    </label>
  );
}

export function TextField({
  error,
  className = "",
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { error?: boolean }) {
  return (
    <input
      className={`${control} h-8 ${error ? "border-cabina-neg" : "border-cabina-b2"} ${cabinaFocus} ${className}`}
      {...props}
    />
  );
}

export function TextArea({
  error,
  className = "",
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { error?: boolean }) {
  return (
    <textarea
      className={`${control} min-h-16 resize-y py-2 ${error ? "border-cabina-neg" : "border-cabina-b2"} ${cabinaFocus} ${className}`}
      {...props}
    />
  );
}

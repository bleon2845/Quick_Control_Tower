import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type ButtonVariant = "primary" | "secondary" | "ghost" | "ink" | "danger";
type ButtonSize = "md" | "lg";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: ReactNode;
  busy?: boolean;
};

const VARIANT: Record<ButtonVariant, string> = {
  primary:
    "bg-cabina-y font-semibold text-cabina-on-y shadow-primary hover:bg-cabina-y-hover disabled:bg-cabina-s3 disabled:text-cabina-t2 disabled:shadow-none",
  secondary:
    "border border-cabina-b2 bg-cabina-s1 font-medium text-cabina-t1 hover:bg-cabina-s2 disabled:bg-cabina-s3 disabled:text-cabina-t2",
  ghost: "font-medium text-cabina-t2 hover:bg-cabina-s3 hover:text-cabina-t1 disabled:text-cabina-t2",
  ink: "bg-cabina-t1 font-semibold text-th-tx hover:bg-cabina-chart-compare disabled:bg-cabina-s3 disabled:text-cabina-t2",
  danger:
    "bg-cabina-neg/10 font-medium text-cabina-neg hover:bg-cabina-neg/20 disabled:bg-cabina-s3 disabled:text-cabina-t2",
};

export function Button({
  variant = "secondary",
  size = "md",
  icon,
  busy = false,
  className = "",
  children,
  disabled,
  type = "button",
  ...props
}: ButtonProps) {
  const iconOnly = children == null || children === false;
  const box = iconOnly
    ? size === "lg"
      ? "h-11 w-11 rounded-[10px]"
      : "h-8 w-8 rounded-lg"
    : size === "lg"
      ? "h-11 rounded-[10px] px-5 text-[15px]"
      : "h-8 rounded-lg px-3 text-[13px]";

  return (
    <button
      type={type}
      disabled={disabled || busy}
      className={`inline-flex items-center justify-center gap-[7px] transition active:translate-y-px disabled:translate-y-0 ${box} ${VARIANT[variant]} ${cabinaFocus} ${className}`}
      {...props}
    >
      {busy ? (
        <span className="h-[18px] w-[18px] animate-spin rounded-full border-2 border-current border-r-transparent" aria-hidden />
      ) : (
        icon
      )}
      {children}
    </button>
  );
}

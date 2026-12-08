import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { QLoader } from "@/shared/ui/q-loader";

type ButtonVariant = "primary" | "secondary" | "ghost" | "ink" | "danger";
type ButtonSize = "md" | "lg";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: ReactNode;
  busy?: boolean;
};

const FACE: Record<ButtonVariant, string> = {
  primary: "bg-cabina-y font-semibold text-cabina-on-y shadow-primary hover:bg-cabina-y-hover",
  secondary: "border border-cabina-b2 bg-cabina-s1 font-medium text-cabina-t1 hover:bg-cabina-s2",
  ghost: "font-medium text-cabina-t2 hover:bg-cabina-s3 hover:text-cabina-t1",
  ink: "bg-cabina-t1 font-semibold text-th-tx hover:bg-cabina-chart-compare",
  danger:
    "border border-cabina-neg bg-[var(--wash-hot)] font-medium text-cabina-neg hover:bg-cabina-s2",
};

const DISABLED_FACE: Record<ButtonVariant, string> = {
  primary: "disabled:bg-cabina-s3 disabled:text-cabina-t2 disabled:shadow-none",
  secondary: "disabled:bg-cabina-s3 disabled:text-cabina-t2",
  ghost: "disabled:text-cabina-t2",
  ink: "disabled:bg-cabina-s3 disabled:text-cabina-t2",
  danger: "disabled:bg-cabina-s3 disabled:text-cabina-t2",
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
  const locked = Boolean(disabled) || busy;

  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-[7px] transition active:translate-y-px disabled:translate-y-0 ${box} ${FACE[variant]} ${disabled ? DISABLED_FACE[variant] : ""} ${cabinaFocus} ${className}`}
      {...props}
      disabled={locked}
      aria-busy={busy || undefined}
    >
      {busy ? <QLoader size="sm" /> : icon}
      {children}
    </button>
  );
}

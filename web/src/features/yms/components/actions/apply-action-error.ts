import { actionErrorKind } from "@/features/yms/model/appointment-actions";
import { fillTemplate } from "@/features/yms/model/format";
import { YmsApiError } from "@/features/yms/model/types";

type ApplyActionErrorArgs = {
  error: unknown;
  t: (key: string) => string;
  setError: (message: string) => void;
  onConflict: () => Promise<unknown>;
  /** Refresca opciones de muelle cuando el código es dock_busy. */
  onDockBusy?: () => Promise<unknown>;
};

/** Mapea YmsApiError de oficina a mensaje + side-effects (refetch / docks). */
export async function applyActionError({
  error,
  t,
  setError,
  onConflict,
  onDockBusy,
}: ApplyActionErrorArgs): Promise<void> {
  if (!(error instanceof YmsApiError)) {
    setError(t("yms.actions.saveError"));
    return;
  }
  const kind = actionErrorKind(error.status, error.code);
  if (kind === "version") {
    setError(t("yms.actions.versionConflict"));
    await onConflict();
    return;
  }
  if (kind === "dock_busy") {
    const number = error.numbers[0] ?? "—";
    setError(fillTemplate(t("yms.actions.dockBusy"), { number }));
    await onDockBusy?.();
    return;
  }
  if (kind === "transition") {
    setError(t("yms.actions.invalidTransition"));
    await onConflict();
    return;
  }
  setError(error.detail);
}

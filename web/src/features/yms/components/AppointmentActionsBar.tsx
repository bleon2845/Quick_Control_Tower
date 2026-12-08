"use client";

import { useEffect, useRef, useState } from "react";
import { ApproveDialog } from "@/features/yms/components/actions/ApproveDialog";
import { CheckInDialog } from "@/features/yms/components/actions/CheckInDialog";
import { CompleteDialog } from "@/features/yms/components/actions/CompleteDialog";
import { DockInDialog } from "@/features/yms/components/actions/DockInDialog";
import { ModifyDialog } from "@/features/yms/components/actions/ModifyDialog";
import { ReasonDialog } from "@/features/yms/components/actions/ReasonDialog";
import { RescheduleDialog } from "@/features/yms/components/actions/RescheduleDialog";
import {
  primaryAction,
  visibleActions,
  type AppointmentBarAction,
} from "@/features/yms/model/appointment-actions";
import { fillTemplate } from "@/features/yms/model/format";
import type { AppointmentDetail } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";

function statusLabel(status: string | null | undefined, t: (key: string) => string): string {
  if (!status) return "—";
  const map: Record<string, string> = {
    requested: t("yms.status.requested"),
    confirmed: t("yms.status.confirmed"),
    arrived: t("yms.status.arrived"),
    at_dock: t("yms.status.atDock"),
    completed: t("yms.status.completed"),
    no_show: t("yms.status.noShow"),
    cancelled: t("yms.status.cancelled"),
    rejected: t("yms.status.rejected"),
  };
  return map[status] ?? status;
}

type AppointmentActionsBarProps = {
  detail: AppointmentDetail;
  isClient: boolean;
  dockCodeById?: Map<number, string>;
  onRefetch: () => Promise<unknown>;
  onDialogOpenChange: (open: boolean) => void;
};

function focusPanelFallback(from: HTMLElement | null) {
  const panel = from?.closest('[role="dialog"]');
  if (!panel) return;
  const title = panel.querySelector<HTMLElement>("h2");
  if (title) {
    if (!title.hasAttribute("tabindex")) title.tabIndex = -1;
    title.focus();
    return;
  }
  const first = panel.querySelector<HTMLElement>(
    'button, a, input, select, textarea, [tabindex]:not([tabindex="-1"])',
  );
  first?.focus();
}

export function AppointmentActionsBar({
  detail,
  isClient,
  dockCodeById,
  onRefetch,
  onDialogOpenChange,
}: AppointmentActionsBarProps) {
  const { t } = useTranslation();
  const actions = visibleActions(detail.allowed_actions, detail.status);
  const primary = primaryAction(detail.status, detail.allowed_actions);
  const [active, setActive] = useState<AppointmentBarAction | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const barRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!status) return;
    const timer = window.setTimeout(() => setStatus(null), 4_000);
    return () => window.clearTimeout(timer);
  }, [status]);

  function restoreFocus() {
    window.requestAnimationFrame(() => {
      const trigger = triggerRef.current;
      if (trigger && document.contains(trigger) && !trigger.disabled) {
        trigger.focus();
        return;
      }
      focusPanelFallback(barRef.current);
    });
  }

  function label(action: AppointmentBarAction): string {
    switch (action) {
      case "confirm":
        return t("yms.actions.approve");
      case "modify":
        return t("yms.actions.modify");
      case "reschedule":
        return t("yms.actions.reschedule");
      case "reject":
        return t("yms.actions.reject");
      case "cancel":
        return isClient
          ? t("yms.actions.cancelRequest")
          : t("yms.actions.cancelAppointment");
      case "check_in":
        return t("yms.actions.checkIn");
      case "dock_in":
        return t("yms.actions.dockIn");
      case "complete":
        return t("yms.actions.complete");
      case "mark_no_show":
        return t("yms.actions.markNoShow");
      case "revert":
        return fillTemplate(t("yms.actions.revertTitle"), {
          status: statusLabel(detail.revert_to, t),
        });
      default:
        return action;
    }
  }

  function buttonVariant(
    action: AppointmentBarAction,
  ): "primary" | "secondary" | "danger" | "ghost" {
    if (action === primary) return "primary";
    if (action === "mark_no_show" || action === "reject" || action === "cancel") {
      return "danger";
    }
    if (action === "revert") return "ghost";
    return "secondary";
  }

  function succeeded(action: AppointmentBarAction) {
    setActive(null);
    onDialogOpenChange(false);
    setStatus(t(`yms.actions.success.${action}` as "yms.actions.success.confirm"));
    restoreFocus();
  }

  function closeDialog() {
    setActive(null);
    onDialogOpenChange(false);
    restoreFocus();
  }

  if (actions.length === 0 && !status) return null;

  const dockCode =
    detail.dock_id != null ? dockCodeById?.get(detail.dock_id) ?? null : null;

  return (
    <>
      <div
        ref={barRef}
        className="flex flex-wrap gap-2 border-t border-cabina-b1 bg-cabina-s1 p-3"
      >
        {status ? (
          <p className="w-full text-[13px] text-cabina-pos" role="status">
            {status}
          </p>
        ) : null}
        {actions.map((action) => (
          <Button
            key={action}
            variant={buttonVariant(action)}
            onClick={(event) => {
              triggerRef.current = event.currentTarget;
              setStatus(null);
              setActive(action);
              onDialogOpenChange(true);
            }}
          >
            {label(action)}
          </Button>
        ))}
      </div>

      {active === "confirm" ? (
        <ApproveDialog
          detail={detail}
          onClose={closeDialog}
          onSuccess={() => succeeded("confirm")}
          onConflict={onRefetch}
        />
      ) : null}
      {active === "modify" ? (
        <ModifyDialog
          detail={detail}
          onClose={closeDialog}
          onSuccess={() => succeeded("modify")}
          onConflict={onRefetch}
        />
      ) : null}
      {active === "reschedule" ? (
        <RescheduleDialog
          detail={detail}
          onClose={closeDialog}
          onSuccess={() => succeeded("reschedule")}
          onConflict={onRefetch}
        />
      ) : null}
      {active === "check_in" ? (
        <CheckInDialog
          detail={detail}
          onClose={closeDialog}
          onSuccess={() => succeeded("check_in")}
          onConflict={onRefetch}
        />
      ) : null}
      {active === "dock_in" ? (
        <DockInDialog
          detail={detail}
          onClose={closeDialog}
          onSuccess={() => succeeded("dock_in")}
          onConflict={onRefetch}
        />
      ) : null}
      {active === "complete" ? (
        <CompleteDialog
          detail={detail}
          dockCode={dockCode}
          onClose={closeDialog}
          onSuccess={() => succeeded("complete")}
          onConflict={onRefetch}
        />
      ) : null}
      {active === "reject" ||
      active === "cancel" ||
      active === "mark_no_show" ||
      active === "revert" ? (
        <ReasonDialog
          action={active}
          detail={detail}
          isClient={isClient}
          onClose={closeDialog}
          onSuccess={() => succeeded(active)}
          onConflict={onRefetch}
        />
      ) : null}
    </>
  );
}

"use client";

import { Button } from "@/shared/ui/button";
import { Modal } from "@/shared/ui/modal";

type RatesConfirmDialogProps = {
  open: boolean;
  title: string;
  body: string;
  confirmLabel: string;
  cancelLabel: string;
  closeLabel: string;
  onConfirm: () => void;
  onClose: () => void;
};

export function RatesConfirmDialog({
  open,
  title,
  body,
  confirmLabel,
  cancelLabel,
  closeLabel,
  onConfirm,
  onClose,
}: RatesConfirmDialogProps) {
  return (
    <Modal open={open} title={title} closeLabel={closeLabel} onClose={onClose}>
      <p className="text-[13px] text-cabina-t2">{body}</p>
      <div className="mt-6 flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>
          {cancelLabel}
        </Button>
        <Button variant="primary" onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}

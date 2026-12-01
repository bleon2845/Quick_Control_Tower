import type { BadgeTone } from "@/shared/ui/status-badge";

export function priorityTone(priority: string): BadgeTone {
  if (priority === "Urgent") return "neg";
  if (priority === "P1") return "warn";
  if (priority === "Validate") return "y";
  if (priority === "Pending Arrive") return "info";
  return "n";
}

export function statusTone(status: string): BadgeTone {
  const key = status.trim().toLowerCase();
  if (key === "late") return "neg";
  if (key === "delivered") return "pos";
  if (key === "new" || key === "shipped" || key.startsWith("awaiting")) return "y";
  return "n";
}

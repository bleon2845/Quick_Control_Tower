export function formatRelativeTime(isoOrMs: number | Date | null | undefined): string {
  if (isoOrMs == null) return "Never";
  const then = isoOrMs instanceof Date ? isoOrMs.getTime() : isoOrMs;
  const diffSec = Math.max(0, Math.floor((Date.now() - then) / 1000));
  if (diffSec < 10) return "Just now";
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin} min ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr} hr ago`;
  return `${Math.floor(diffHr / 24)} d ago`;
}

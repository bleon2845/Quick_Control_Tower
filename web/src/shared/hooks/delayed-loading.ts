export const DELAYED_LOADING_DELAY_MS = 300;
export const DELAYED_LOADING_MIN_VISIBLE_MS = 500;

export type DelayedLoadingPhase = {
  visible: boolean;
  loadingSince: number | null;
  shownAt: number | null;
};

export const INITIAL_DELAYED_LOADING: DelayedLoadingPhase = {
  visible: false,
  loadingSince: null,
  shownAt: null,
};

/** Becomes visible only after `delayMs` of loading, then stays up for at least `minVisibleMs`. */
export function reduceDelayedLoading(
  phase: DelayedLoadingPhase,
  isLoading: boolean,
  now: number,
  delayMs = DELAYED_LOADING_DELAY_MS,
  minVisibleMs = DELAYED_LOADING_MIN_VISIBLE_MS,
): DelayedLoadingPhase {
  if (isLoading) {
    const loadingSince = phase.loadingSince ?? now;
    if (phase.visible) {
      return { visible: true, loadingSince, shownAt: phase.shownAt ?? now };
    }
    if (now - loadingSince >= delayMs) {
      return { visible: true, loadingSince, shownAt: now };
    }
    return { visible: false, loadingSince, shownAt: null };
  }

  if (!phase.visible || phase.shownAt == null) return INITIAL_DELAYED_LOADING;
  if (now - phase.shownAt >= minVisibleMs) return INITIAL_DELAYED_LOADING;
  return { visible: true, loadingSince: null, shownAt: phase.shownAt };
}

/** Milliseconds until the next visibility change, or null when the phase is stable. */
export function delayedLoadingWait(
  phase: DelayedLoadingPhase,
  isLoading: boolean,
  now: number,
  delayMs = DELAYED_LOADING_DELAY_MS,
  minVisibleMs = DELAYED_LOADING_MIN_VISIBLE_MS,
): number | null {
  if (isLoading && !phase.visible && phase.loadingSince != null) {
    return Math.max(0, delayMs - (now - phase.loadingSince));
  }
  if (!isLoading && phase.visible && phase.shownAt != null) {
    return Math.max(0, minVisibleMs - (now - phase.shownAt));
  }
  return null;
}

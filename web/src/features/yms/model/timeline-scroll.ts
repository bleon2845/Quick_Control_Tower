/** Decisión pura del scroll automático de la grilla YMS. */

export function timelineAutoScrollKey(siteId: number, date: string, scale: string): string {
  return `${siteId}|${date}|${scale}`;
}

/** Solo al montar / cambiar sitio, fecha o escala, y cuando ya hay ancho medido. */
export function shouldRunTimelineAutoScroll(
  lastKey: string | null,
  nextKey: string,
  trackWidth: number,
): boolean {
  return trackWidth > 0 && lastKey !== nextKey;
}

export function timelineAutoScrollLeft(args: {
  isToday: boolean;
  nowOffsetPx: number | null;
  viewportWidth: number;
  labelWidth: number;
}): number {
  if (args.isToday && args.nowOffsetPx != null) {
    return Math.max(0, args.labelWidth + args.nowOffsetPx - args.viewportWidth / 3);
  }
  return 0;
}

/** Conserva la posición relativa al cambiar px/minuto (p. ej. resize). */
export function preserveScrollLeftOnPxChange(
  scrollLeft: number,
  previousPxPerMin: number,
  nextPxPerMin: number,
): number {
  if (previousPxPerMin <= 0 || nextPxPerMin <= 0 || previousPxPerMin === nextPxPerMin) {
    return scrollLeft;
  }
  return scrollLeft * (nextPxPerMin / previousPxPerMin);
}

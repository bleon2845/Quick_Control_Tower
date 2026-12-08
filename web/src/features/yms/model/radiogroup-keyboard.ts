import type { KeyboardEvent } from "react";

/** Navegación por flechas / espacio / Enter para role="radiogroup". */
export function handleRadiogroupKeyDown(
  event: KeyboardEvent<HTMLButtonElement>,
  index: number,
  count: number,
  focusAt: (nextIndex: number) => void,
  selectAt: (nextIndex: number) => void,
): void {
  if (count <= 0) return;
  if (event.key === "ArrowRight" || event.key === "ArrowDown") {
    event.preventDefault();
    focusAt((index + 1) % count);
    return;
  }
  if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
    event.preventDefault();
    focusAt((index - 1 + count) % count);
    return;
  }
  if (event.key === " " || event.key === "Enter") {
    event.preventDefault();
    selectAt(index);
  }
}

export function radiogroupTabIndex(
  index: number,
  selectedIndex: number,
  hasSelection: boolean,
): number {
  if (hasSelection) return index === selectedIndex ? 0 : -1;
  return index === 0 ? 0 : -1;
}

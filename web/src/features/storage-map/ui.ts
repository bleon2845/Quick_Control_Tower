import * as THREE from "three";
import { createMapControls } from "./interaction";
import { aisleEntry, warehouseFocus } from "./layout";
import { createStorageScene, type SlotSelection } from "./scene";
import type { WarehouseLayout } from "./types";

const BACKGROUND = 0xe4e2dc;

export type StorageMapController = {
  focusAisle: (aisleId: string | null) => boolean;
  dispose: () => void;
};

export function mountStorageMap(
  container: HTMLElement,
  canvasLabel: string,
  layout: WarehouseLayout,
  occupiedCodes: ReadonlySet<string>,
  handlers?: {
    onAisleSelect?: (aisleId: string) => void;
    onSlotSelect?: (slot: SlotSelection) => void;
  },
): StorageMapController {
  const canvas = document.createElement("canvas");
  canvas.className = "block h-full w-full touch-none";
  canvas.setAttribute("role", "application");
  canvas.setAttribute("aria-label", canvasLabel);
  container.appendChild(canvas);

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(BACKGROUND, 1);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = false;

  const view = createStorageScene(layout, occupiedCodes);
  const overview = warehouseFocus(layout);
  const distance = view.camera.position.distanceTo(view.target);
  const controls = createMapControls(view.camera, canvas, view.target, Math.max(120, distance * 1.8));
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let pointerDown: { x: number; y: number } | null = null;
  let focusedAisle: string | null = null;

  const focusAisle = (aisleId: string | null): boolean => {
    if (!aisleId) {
      focusedAisle = null;
      view.selectAisle(null);
      view.selectSlot(null);
      controls.flyTo(overview.camera, overview.target);
      return true;
    }
    const aisle = layout.aisles.find((item) => item.id === aisleId);
    if (!aisle) return false;
    const pose = aisleEntry(aisle, layout.slot);
    focusedAisle = aisle.id;
    view.selectAisle(aisle.id);
    controls.flyTo(pose.camera, pose.target);
    return true;
  };

  const onPointerDown = (event: PointerEvent) => {
    pointerDown = { x: event.clientX, y: event.clientY };
  };
  const onPointerUp = (event: PointerEvent) => {
    if (!pointerDown) return;
    const moved = Math.hypot(event.clientX - pointerDown.x, event.clientY - pointerDown.y);
    pointerDown = null;
    if (moved > 6) return;
    const rect = canvas.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, view.camera);
    const hit = view.pick(raycaster);
    if (!hit) return;
    if (hit.kind === "slot") {
      if (focusedAisle !== hit.slot.aisleId) focusAisle(hit.slot.aisleId);
      view.selectSlot(hit.slot.code);
      handlers?.onSlotSelect?.(hit.slot);
      return;
    }
    view.selectSlot(null);
    focusAisle(hit.aisleId);
    handlers?.onAisleSelect?.(hit.aisleId);
  };
  canvas.addEventListener("pointerdown", onPointerDown);
  canvas.addEventListener("pointerup", onPointerUp);

  const resize = () => {
    const width = container.clientWidth;
    const height = container.clientHeight;
    if (width === 0 || height === 0) return;
    renderer.setSize(width, height, false);
    view.camera.aspect = width / height;
    view.camera.updateProjectionMatrix();
  };
  resize();

  const observer = new ResizeObserver(resize);
  observer.observe(container);

  renderer.setAnimationLoop(() => {
    controls.update();
    renderer.render(view.scene, view.camera);
  });

  return {
    focusAisle,
    dispose: () => {
      renderer.setAnimationLoop(null);
      observer.disconnect();
      canvas.removeEventListener("pointerdown", onPointerDown);
      canvas.removeEventListener("pointerup", onPointerUp);
      controls.dispose();
      view.dispose();
      renderer.dispose();
      canvas.remove();
    },
  };
}

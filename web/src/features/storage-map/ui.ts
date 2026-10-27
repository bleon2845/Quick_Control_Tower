import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { enumerateAisle } from "./data";
import { createMapControls } from "./interaction";
import {
  GROUND_Y,
  aisleFrontal,
  aisleTour,
  slotView,
  viewPreset,
  warehouseTour,
  type ViewPreset,
} from "./layout";
import {
  createStorageScene,
  type ColorMode,
  type HighlightFilter,
  type SlotInfo,
  type SlotSelection,
} from "./scene";
import type { AisleLayout, WarehouseLayout } from "./types";

export type NudgeDirection = "left" | "right" | "up" | "down" | "in" | "out";

export type StorageMapController = {
  showOverview: () => void;
  showAisle: (aisleId: string) => boolean;
  setView: (preset: ViewPreset) => void;
  startTour: (aisleId: string | null, onDone?: () => void) => void;
  stopTour: () => void;
  setHighlight: (filter: HighlightFilter) => void;
  setColorMode: (mode: ColorMode) => void;
  setClientFocus: (client: string | null, hex: string | null) => void;
  selectLocation: (code: string | null, fly?: boolean) => boolean;
  nudge: (direction: NudgeDirection) => void;
  dispose: () => void;
};

const UP = new THREE.Vector3(0, 1, 0);

export function mountStorageMap(
  container: HTMLElement,
  canvasLabel: string,
  layout: WarehouseLayout,
  slotInfo: ReadonlyMap<string, SlotInfo>,
  handlers?: {
    onAislePick?: (aisleId: string) => void;
    onSlotPick?: (slot: SlotSelection) => void;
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
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.95;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  // The racks never move, so the shadow map is redrawn only when the scene changes.
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  const view = createStorageScene(layout, slotInfo);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const environment = pmrem.fromScene(room, 0.04).texture;
  room.dispose();
  view.scene.environment = environment;
  view.scene.environmentIntensity = 0.55;

  const overview = viewPreset(layout, "overview");
  const span = Math.max(layout.building.width, layout.building.depth, 40);
  const controls = createMapControls(view.camera, canvas, view.target, Math.max(span * 3, 1100));
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const aislesById = new Map(layout.aisles.map((aisle) => [aisle.id, aisle]));
  const locations = new Map<string, { aisle: AisleLayout; column: number; level: string }>();
  for (const aisle of layout.aisles) {
    for (const row of enumerateAisle(aisle)) locations.set(row.code, { aisle, column: row.column, level: row.level });
  }
  let pointerDown: { x: number; y: number } | null = null;
  let focusedAisle: string | null = null;
  /** Set while a tour runs; called when it ends or the user grabs the camera. */
  let tourDone: (() => void) | null = null;
  const endTour = () => {
    const done = tourDone;
    tourDone = null;
    done?.();
  };
  const stopCamera = () => {
    tourDone = null;
    controls.stop();
  };

  const setFov = (fov: number) => {
    if (view.camera.fov === fov) return;
    view.camera.fov = fov;
    view.camera.updateProjectionMatrix();
  };

  const isolate = (aisleId: string | null) => {
    focusedAisle = aisleId;
    view.isolateAisle(aisleId);
    view.showLocationLabels(aisleId);
    renderer.shadowMap.needsUpdate = true;
  };

  const showOverview = () => {
    stopCamera();
    isolate(null);
    setFov(45);
    controls.flyTo(overview.camera, overview.target);
  };

  const showAisle = (aisleId: string): boolean => {
    const aisle = aislesById.get(aisleId);
    if (!aisle) return false;
    stopCamera();
    isolate(aisle.id);
    setFov(50);
    const pose = aisleFrontal(aisle, layout.slot, undefined, 50);
    controls.flyTo(pose.camera, pose.target);
    return true;
  };

  const selectLocation = (code: string | null, fly = true): boolean => {
    if (!code) {
      view.selectSlot(null);
      return false;
    }
    const place = locations.get(code);
    if (!place) return false;
    if (focusedAisle && focusedAisle !== place.aisle.id) isolate(place.aisle.id);
    view.selectSlot(code);
    if (fly) {
      stopCamera();
      setFov(55);
      const pose = slotView(place.aisle, layout.slot, place.column, place.level);
      controls.flyTo(pose.camera, pose.target, 1.1);
    }
    return true;
  };

  const nudge = (direction: NudgeDirection) => {
    const camera = view.camera;
    const distance = camera.position.distanceTo(controls.target);
    const step = Math.min(Math.max(distance * 0.14, 1.1), 14);
    if (tourDone) {
      controls.stop();
      endTour();
    }
    if (direction === "in" || direction === "out") {
      controls.dolly(direction === "in" ? step : -step);
      return;
    }
    camera.updateMatrixWorld();
    const forward = new THREE.Vector3().subVectors(controls.target, camera.position).normalize();
    const lookingDown = forward.y < -0.85;
    let offset: THREE.Vector3;
    if (direction === "left" || direction === "right") {
      const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
      right.y = 0;
      if (right.lengthSq() < 1e-6) right.set(1, 0, 0);
      right.normalize();
      const aisle = focusedAisle ? aislesById.get(focusedAisle) : undefined;
      if (aisle) {
        // Inside an aisle, left/right always walks along the rack run.
        const axis = aisle.orientation === "z" ? new THREE.Vector3(0, 0, 1) : new THREE.Vector3(1, 0, 0);
        right.copy(axis.multiplyScalar(Math.sign(right.dot(axis)) || 1));
      }
      offset = right.multiplyScalar(direction === "right" ? step : -step);
    } else if (lookingDown) {
      const screenUp = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
      screenUp.y = 0;
      if (screenUp.lengthSq() < 1e-6) screenUp.set(0, 0, -1);
      offset = screenUp.normalize().multiplyScalar(direction === "up" ? step : -step);
    } else {
      offset = UP.clone().multiplyScalar(direction === "up" ? step * 0.6 : -step * 0.6);
    }
    const inside =
      camera.position.x > 0 &&
      camera.position.x < view.shell.width &&
      camera.position.z > 0 &&
      camera.position.z < view.shell.depth;
    controls.shift(offset, inside ? 0.4 : GROUND_Y + 0.6);
  };

  const onPointerDown = (event: PointerEvent) => {
    controls.stop();
    endTour();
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
      handlers?.onSlotPick?.(hit.slot);
      return;
    }
    handlers?.onAislePick?.(hit.aisleId);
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

  const started = performance.now();
  renderer.setAnimationLoop(() => {
    controls.update();
    view.update((performance.now() - started) / 1000);
    renderer.render(view.scene, view.camera);
  });

  return {
    showOverview,
    showAisle,
    setView: (preset) => {
      stopCamera();
      setFov(preset === "docks" ? 55 : 45);
      const pose = viewPreset(layout, preset);
      controls.flyTo(pose.camera, pose.target, 1.8);
    },
    startTour: (aisleId, onDone) => {
      stopCamera();
      tourDone = onDone ?? null;
      const aisle = aisleId ? aislesById.get(aisleId) : undefined;
      view.selectSlot(null);
      if (aisle) {
        isolate(aisle.id);
        setFov(50);
        controls.flyPath(aisleTour(aisle, layout.slot), endTour);
        return;
      }
      isolate(null);
      setFov(55);
      controls.flyPath(warehouseTour(layout), endTour);
    },
    stopTour: () => {
      controls.stop();
      endTour();
    },
    setHighlight: (filter) => view.setHighlight(filter),
    setColorMode: (mode) => view.setColorMode(mode),
    setClientFocus: (client, hex) => view.setClientFocus(client, hex),
    selectLocation,
    nudge,
    dispose: () => {
      renderer.setAnimationLoop(null);
      observer.disconnect();
      canvas.removeEventListener("pointerdown", onPointerDown);
      canvas.removeEventListener("pointerup", onPointerUp);
      controls.dispose();
      view.dispose();
      environment.dispose();
      pmrem.dispose();
      renderer.dispose();
      canvas.remove();
    },
  };
}

import type gsap from "gsap";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { enumerateAisle } from "./data";
import { createMapControls } from "./interaction";
import {
  GROUND_Y,
  aisleFrontal,
  guidedTour,
  slotView,
  viewPreset,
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
  startGuidedTour: (
    aisleId: string | null,
    code: string | null,
    handlers: GuidedTourHandlers,
    options?: { reducedMotion?: boolean },
  ) => void;
  /** Read-only hit test. Does not select or move the camera. */
  pickAt: (clientX: number, clientY: number) => SlotSelection | null;
  pauseTour: (paused: boolean) => void;
  seekTourStop: (stop: number) => void;
  setTourSpeed: (speed: number) => void;
  stopTour: () => void;
  setHighlight: (filter: HighlightFilter) => void;
  setColorMode: (mode: ColorMode) => void;
  setClientFocus: (client: string | null, hex: string | null) => void;
  selectLocation: (code: string | null, fly?: boolean) => boolean;
  nudge: (direction: NudgeDirection) => void;
  dispose: () => void;
};

export type GuidedTourHandlers = {
  /** The tour reached a new stop (0 to 3). */
  onStop: (stop: number) => void;
  /** Progress inside the current stop, from 0 to 1. */
  onProgress: (stop: number, progress: number) => void;
  onDone: () => void;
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
  renderer.shadowMap.type = THREE.PCFShadowMap;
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
  /** The running guided tour; the camera ignores the pointer until it ends. */
  let tour: { timeline: gsap.core.Timeline; starts: number[]; reduced: boolean } | null = null;
  const stopCamera = () => {
    tour = null;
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
    if (tour) return;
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
    if (tour) return;
    controls.stop();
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
      isolate(null);
      setFov(preset === "docks" ? 55 : 45);
      const pose = viewPreset(layout, preset);
      controls.flyTo(pose.camera, pose.target, 1.8);
    },
    pickAt: (clientX, clientY) => {
      const rect = canvas.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return null;
      pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, view.camera);
      const hit = view.pick(raycaster);
      return hit?.kind === "slot" ? hit.slot : null;
    },
    startGuidedTour: (aisleId, code, tourHandlers, options) => {
      stopCamera();
      isolate(null);
      view.selectSlot(null);
      setFov(52);
      const place = code ? locations.get(code) : undefined;
      const aisle = place?.aisle ?? (aisleId ? aislesById.get(aisleId) : undefined) ?? layout.aisles[0];
      const finish = place ? slotView(place.aisle, layout.slot, place.column, place.level) : undefined;
      const stops = guidedTour(layout, aisle, finish);
      const starts: number[] = [];
      let total = 0;
      for (const stop of stops) {
        starts.push(total);
        total += stop.reduce((sum, step) => sum + step.duration, 0);
      }
      starts.push(total);
      const timeline = controls.flyPath(stops.flat(), () => {
        tour = null;
        tourHandlers.onProgress(stops.length - 1, 1);
        tourHandlers.onDone();
      });
      if (!timeline) return;
      const reduced = options?.reducedMotion === true;
      tour = { timeline, starts, reduced };
      let current = -1;
      const report = () => {
        const time = timeline.time();
        let stop = 0;
        while (stop < stops.length - 1 && time >= (starts[stop + 1] ?? total)) stop += 1;
        if (stop !== current) {
          current = stop;
          view.selectSlot(stop === stops.length - 1 ? code : null);
          tourHandlers.onStop(stop);
        }
        const from = starts[stop] ?? 0;
        const to = starts[stop + 1] ?? total;
        tourHandlers.onProgress(stop, to > from ? (time - from) / (to - from) : 1);
      };
      timeline.eventCallback("onUpdate", report);
      if (reduced) {
        timeline.pause();
        timeline.seek(Math.max(0, (starts[1] ?? total) - 0.002), false);
      }
      report();
    },
    pauseTour: (paused) => {
      if (!tour) return;
      if (tour.reduced) {
        if (paused) return;
        const time = tour.timeline.time();
        let stop = 0;
        while (stop < tour.starts.length - 2 && time >= (tour.starts[stop + 1] ?? 0) - 0.01) stop += 1;
        const last = tour.starts.length - 2;
        if (stop >= last) {
          tour.timeline.progress(1);
          return;
        }
        tour.timeline.seek(Math.max(0, (tour.starts[stop + 2] ?? tour.timeline.duration()) - 0.002), false);
        return;
      }
      if (paused) tour.timeline.pause();
      else tour.timeline.play();
    },
    seekTourStop: (stop) => {
      if (!tour) return;
      const index = Math.max(0, Math.min(stop, tour.starts.length - 2));
      if (tour.reduced) {
        tour.timeline.seek(Math.max(0, (tour.starts[index + 1] ?? tour.timeline.duration()) - 0.002), false);
        return;
      }
      const time = tour.starts[index] ?? 0;
      // A hair past the boundary so the new stop is the one reported.
      tour.timeline.seek(time + 0.001, false);
    },
    setTourSpeed: (speed) => {
      tour?.timeline.timeScale(speed);
    },
    stopTour: () => stopCamera(),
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

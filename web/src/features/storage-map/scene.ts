import * as THREE from "three";
import { enumerateAisle } from "./data";
import { addNeighborhood, pointAlong, polylineLength, type NeighborhoodBuild } from "./neighborhood";
import {
  CARTON_LAYER_HEIGHT,
  DEFAULT_TIHI_LAYERS,
  DOOR_HEIGHT,
  DOOR_WIDTH,
  GROUND_Y,
  PALLET_THICKNESS,
  FLOOR_MARKS,
  aisleBounds,
  buildingShell,
  deckTopY,
  levelParts,
  rackMetrics,
  slotAlong,
  viewPreset,
  warehouseFocus,
  worldPoint,
  type BuildingShell,
} from "./layout";
import {
  asphaltTexture,
  calloutTexture,
  brandedSignTexture,
  canvasTexture,
  cartonTexture,
  ceilingTexture,
  concreteTexture,
  grassTexture,
  palletTexture,
  rollDoorTexture,
  seeded,
  signTexture,
  stagingFloorTexture,
  quickDecalTexture,
  quickTrailerTexture,
  wallPanelTexture,
  walkwayTexture,
  wireDeckTexture,
  type QuickLivery,
} from "./textures";
import type { AisleLayout, SlotSize, Vec3, WarehouseLayout } from "./types";

const UPRIGHT = 0x1d3047;
const BEAM = 0xe2601c;
const SAFETY = 0xf2c200;
const PILLAR = 0x1c1d20;
const STEEL_DARK = 0x2a3340;
const LANE = 0xf2c200;

const HIGHLIGHT_COLORS: Record<Exclude<HighlightFilter, "none">, number> = {
  empty: 0x38bdf8,
  occupied: 0x22c55e,
  multi: 0xe11d48,
};

export type SlotSelection = {
  code: string;
  aisleId: string;
  column: number;
  level: string;
};

/** What the scene needs to know about an occupied location. */
export type SlotInfo = {
  color: string;
  skus: number;
  quantity: number;
  /** Every client with stock in the location, trimmed. */
  clients: string[];
};

export type HighlightFilter = "none" | "empty" | "occupied" | "multi";
export type ColorMode = "client" | "real";

export type MapHit =
  | { kind: "slot"; slot: SlotSelection }
  | { kind: "aisle"; aisleId: string };

export type StorageScene = {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  target: THREE.Vector3;
  shell: BuildingShell;
  pick: (raycaster: THREE.Raycaster) => MapHit | null;
  isolateAisle: (aisleId: string | null) => void;
  showLocationLabels: (aisleId: string | null) => void;
  setHighlight: (filter: HighlightFilter) => void;
  setColorMode: (mode: ColorMode) => void;
  /** Paint one client's cartons in its color and every other carton grey. */
  setClientFocus: (client: string | null, hex: string | null) => void;
  selectSlot: (code: string | null) => boolean;
  update: (seconds: number) => void;
  dispose: () => void;
};

type AisleSlots = {
  aisle: AisleLayout;
  rows: Array<SlotSelection & { info: SlotInfo | undefined; cell: THREE.Vector3 }>;
  highlightFill: THREE.InstancedMesh;
  highlightEdges: THREE.LineSegments;
  cartons: THREE.InstancedMesh | null;
  cartonOwners: Array<{ code: string; jitter: number }>;
};

type Wall = {
  material: THREE.MeshStandardMaterial;
  decor: THREE.Group;
  /** Point on the outer face and the outward normal. */
  point: THREE.Vector3;
  normal: THREE.Vector3;
};

type Mover = (seconds: number) => void;

export function createStorageScene(
  layout: WarehouseLayout,
  slotInfo: ReadonlyMap<string, SlotInfo> = new Map(),
): StorageScene {
  const disposer = new Disposer();
  const shell = buildingShell(layout);
  const span = Math.max(layout.building.width, layout.building.depth, 40);
  const scene = new THREE.Scene();
  scene.background = disposer.track(
    canvasTexture(4, 256, (context, width, height) => {
      const gradient = context.createLinearGradient(0, 0, 0, height);
      gradient.addColorStop(0, "#F7F9FB");
      gradient.addColorStop(0.55, "#EDF1F5");
      gradient.addColorStop(1, "#E2E7EC");
      context.fillStyle = gradient;
      context.fillRect(0, 0, width, height);
    }),
  );
  // The real neighborhood reaches ~650 m out, so the haze starts far away.
  scene.fog = new THREE.Fog(0xe9edf1, Math.max(span * 1.6, 380), Math.max(span * 5, 1600));

  addLights(scene, layout, shell);
  const hood = addNeighborhood(scene, (item) => disposer.track(item), shell);
  addGround(scene, disposer, layout, shell, hood);
  const walls = addBuilding(scene, disposer, layout, shell);
  const ceiling = addCeiling(scene, disposer, layout, shell);
  addDockInterior(scene, disposer, layout, shell);
  addStagingLoads(scene, disposer, shell);
  const movers: Mover[] = [];
  addYardTraffic(scene, disposer, layout, shell, movers, hood);
  movers.push(addForklift(scene, disposer, layout));

  const steel = {
    upright: disposer.track(
      new THREE.MeshStandardMaterial({ color: UPRIGHT, roughness: 0.42, metalness: 0.55 }),
    ),
    beam: disposer.track(new THREE.MeshStandardMaterial({ color: BEAM, roughness: 0.4, metalness: 0.35 })),
    safety: disposer.track(new THREE.MeshStandardMaterial({ color: SAFETY, roughness: 0.45, metalness: 0.2 })),
    wire: disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(wireDeckTexture()),
        color: 0xffffff,
        roughness: 0.35,
        metalness: 0.75,
        alphaTest: 0.35,
        side: THREE.DoubleSide,
      }),
    ),
    lane: disposer.track(new THREE.MeshStandardMaterial({ color: LANE, roughness: 0.6 })),
  };
  const invisible = disposer.track(
    new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }),
  );

  const pickables: THREE.Object3D[] = [];
  const aisleGroups = new Map<string, THREE.Group>();
  for (const aisle of layout.aisles) {
    const group = new THREE.Group();
    group.name = `aisle-${aisle.id}`;
    scene.add(group);
    aisleGroups.set(aisle.id, group);
    addAisleFloor(group, disposer, steel.lane, aisle, layout.slot);
    addRack(group, disposer, aisle, layout.slot, steel);
    pickables.push(addAisleSign(group, disposer, aisle, layout.slot));
    pickables.push(addAislePick(group, disposer, invisible, aisle, layout.slot));
  }

  const cartonReal = disposer.track(
    new THREE.MeshStandardMaterial({ map: disposer.track(cartonTexture("kraft")), roughness: 0.82, metalness: 0 }),
  );
  // Client mode paints a light board so each client's color shows true.
  const cartonTint = disposer.track(
    new THREE.MeshStandardMaterial({ map: disposer.track(cartonTexture("neutral")), roughness: 0.7, metalness: 0 }),
  );
  const slots = addSlots(aisleGroups, disposer, layout, slotInfo, invisible, cartonReal);
  const slotMeshes = slots.pickMeshes;
  const bySlot = new Map<string, AisleSlots["rows"][number]>();
  for (const entry of slots.aisles) {
    for (const row of entry.rows) bySlot.set(row.code, row);
  }

  const labelGroup = new THREE.Group();
  labelGroup.name = "location-labels";
  scene.add(labelGroup);

  const marker = createSelectionMarker(disposer, layout.slot);
  scene.add(marker.group);

  const focus = warehouseFocus(layout);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.15, Math.max(1200, span * 10));
  camera.position.set(focus.camera.x, focus.camera.y, focus.camera.z);
  const aislesById = new Map(layout.aisles.map((aisle) => [aisle.id, aisle]));
  const scratch = new THREE.Vector3();
  let colorMode: ColorMode = "client";
  let clientFocus: { client: string; color: THREE.Color } | null = null;
  const muted = new THREE.Color(0xc4c7cc);

  const paintCartons = () => {
    const color = new THREE.Color();
    for (const entry of slots.aisles) {
      const mesh = entry.cartons;
      if (!mesh) continue;
      mesh.material = colorMode === "client" || clientFocus ? cartonTint : cartonReal;
      entry.cartonOwners.forEach((owner, index) => {
        const info = slotInfo.get(owner.code);
        if (clientFocus) {
          color.copy(info?.clients.includes(clientFocus.client) ? clientFocus.color : muted);
        } else if (colorMode === "client" && info) {
          color.set(info.color);
        } else {
          const tone = 0.9 + owner.jitter * 0.1;
          color.setRGB(tone, tone * 0.98, tone * 0.95);
        }
        mesh.setColorAt(index, color);
      });
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    }
  };
  paintCartons();

  return {
    scene,
    camera,
    target: new THREE.Vector3(focus.target.x, focus.target.y, focus.target.z),
    shell,
    pick: (raycaster) => {
      const visibleSlots = slotMeshes.filter((mesh) => mesh.parent?.visible !== false);
      const slotHit = raycaster.intersectObjects(visibleSlots, false)[0];
      if (slotHit && slotHit.instanceId !== undefined) {
        const rows = slotHit.object.userData.items as SlotSelection[] | undefined;
        const slot = rows?.[slotHit.instanceId];
        if (slot) return { kind: "slot", slot };
      }
      const visiblePicks = pickables.filter((item) => item.parent?.visible !== false);
      const aisleHit = raycaster.intersectObjects(visiblePicks, false)[0];
      const aisleId = aisleHit?.object.userData.aisleId;
      return typeof aisleId === "string" ? { kind: "aisle", aisleId } : null;
    },
    isolateAisle: (aisleId) => {
      for (const [id, group] of aisleGroups) {
        group.visible = aisleId === null || id === aisleId;
      }
    },
    showLocationLabels: (aisleId) => {
      clearLabels(labelGroup);
      const aisle = aisleId ? aislesById.get(aisleId) : undefined;
      if (aisle) addLocationLabels(labelGroup, aisle, layout.slot);
    },
    setHighlight: (filter) => {
      for (const entry of slots.aisles) applyHighlight(entry, filter, layout.slot);
    },
    setColorMode: (mode) => {
      colorMode = mode;
      paintCartons();
    },
    setClientFocus: (client, hex) => {
      clientFocus = client && hex ? { client, color: new THREE.Color(hex) } : null;
      paintCartons();
    },
    selectSlot: (code) => {
      const row = code ? bySlot.get(code) : undefined;
      const aisle = row ? aislesById.get(row.aisleId) : undefined;
      if (!row || !aisle || !code) {
        marker.hide();
        return false;
      }
      marker.show(aisle, row.cell, code);
      return true;
    },
    update: (seconds) => {
      for (const move of movers) move(seconds);
      if (hood.label) {
        // Same size on screen from any distance; hidden when the camera is close.
        const distance = camera.position.distanceTo(hood.label.position);
        hood.label.visible = distance > 150;
        const width = distance * 0.3;
        hood.label.scale.set(width, width * (220 / 1400), 1);
      }
      marker.pulse(seconds);
      const inside =
        camera.position.x > 0 &&
        camera.position.x < shell.width &&
        camera.position.z > 0 &&
        camera.position.z < shell.depth;
      ceiling.visible = inside && camera.position.y < shell.roofY - 0.2;
      const high = camera.position.y > shell.roofY + 1.5;
      for (const wall of walls) {
        scratch.copy(camera.position).sub(wall.point);
        const outside = scratch.dot(wall.normal) > 0;
        const cut = high && outside;
        const opacity = cut ? 0.1 : 1;
        if (wall.material.opacity !== opacity) {
          wall.material.opacity = opacity;
          wall.material.transparent = cut;
          wall.material.depthWrite = !cut;
          wall.material.needsUpdate = true;
        }
        wall.decor.visible = !cut;
      }
    },
    dispose: () => {
      clearLabels(labelGroup);
      marker.dispose();
      scene.clear();
      disposer.dispose();
    },
  };
}

/* ------------------------------------------------------------------ lights */

function addLights(scene: THREE.Scene, layout: WarehouseLayout, shell: BuildingShell): void {
  const hemi = new THREE.HemisphereLight(0xdfe7f0, 0x3f3a36, 0.75);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xfff2de, 1.7);
  const center = new THREE.Vector3(shell.width / 2, 0, shell.depth / 2 - 8);
  sun.position.set(center.x - 30, 80, center.z - 45);
  sun.target.position.copy(center);
  sun.castShadow = true;
  const half = Math.max(shell.width, shell.depth + 30) * 0.72 + 10;
  sun.shadow.camera.left = -half;
  sun.shadow.camera.right = half;
  sun.shadow.camera.top = half;
  sun.shadow.camera.bottom = -half;
  sun.shadow.camera.near = 10;
  sun.shadow.camera.far = 260;
  const size = half > 70 ? 4096 : 2048;
  sun.shadow.mapSize.set(size, size);
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.04;
  sun.shadow.radius = 3;
  scene.add(sun, sun.target);
  // Cool fill from the dock side so rack faces are not flat in shadow.
  const fill = new THREE.DirectionalLight(0xcfe0ff, 0.55);
  fill.position.set(center.x + 40, 30, -60);
  fill.target.position.copy(center);
  scene.add(fill, fill.target);
  void layout;
}

/* ------------------------------------------------------------------ ground */

function addGround(
  scene: THREE.Scene,
  disposer: Disposer,
  layout: WarehouseLayout,
  shell: BuildingShell,
  hood: NeighborhoodBuild | null,
): void {
  const width = shell.width;
  const depth = shell.depth;
  const span = Math.max(width, depth, 40);

  if (hood) {
    addDockApron(scene, disposer, shell, hood);
    addFloor(scene, disposer, shell);
    return;
  }

  const grassSize = span * 8;
  const grass = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(grassSize, grassSize)),
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(grassTexture(grassSize / 8, grassSize / 8)),
        roughness: 0.95,
      }),
    ),
  );
  grass.rotation.x = -Math.PI / 2;
  grass.position.set(width / 2, GROUND_Y - 0.03, depth / 2);
  grass.receiveShadow = true;
  scene.add(grass);

  // Truck court in front of the docks plus a perimeter drive.
  const yardX0 = -34;
  const yardX1 = width + 34;
  const yardZ0 = -46;
  const yardZ1 = depth + 8;
  const asphalt = disposer.track(
    new THREE.MeshStandardMaterial({
      map: disposer.track(asphaltTexture((yardX1 - yardX0) / 6, (yardZ1 - yardZ0) / 6)),
      roughness: 0.92,
    }),
  );
  const court = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(yardX1 - yardX0, yardZ1 - yardZ0)),
    asphalt,
  );
  court.rotation.x = -Math.PI / 2;
  court.position.set((yardX0 + yardX1) / 2, GROUND_Y - 0.01, (yardZ0 + yardZ1) / 2);
  court.receiveShadow = true;
  scene.add(court);

  addFloor(scene, disposer, shell);

  const white = disposer.track(new THREE.MeshBasicMaterial({ color: 0xe8e8e2 }));
  const lines: Array<{ material: THREE.Material; x: number; z: number; sx: number; sz: number }> = [];
  addStallLines(lines, disposer, shell);
  // Two-lane road along the front fence.
  for (let x = yardX0 + 2; x < yardX1 - 2; x += 6) {
    lines.push({ material: white, x: x + 1.5, z: -33, sx: 3, sz: 0.16 });
  }
  lines.push({ material: white, x: (yardX0 + yardX1) / 2, z: -28.5, sx: yardX1 - yardX0 - 4, sz: 0.14 });
  lines.push({ material: white, x: (yardX0 + yardX1) / 2, z: -37.5, sx: yardX1 - yardX0 - 4, sz: 0.14 });
  drawLines(scene, disposer, lines);

  addFence(scene, disposer, yardX0 + 1, yardX1 - 1, yardZ0 + 1, yardZ1 - 1);
  addLightPoles(scene, disposer, yardX0, yardX1, viewPreset(layout, "exterior").camera.x);
  addTrees(scene, disposer, yardX0, yardX1, yardZ0, yardZ1);
  addParkedCars(scene, disposer);
}

/** Paved truck court between our dock face and the building across it (real data). */
function addDockApron(scene: THREE.Scene, disposer: Disposer, shell: BuildingShell, hood: NeighborhoodBuild): void {
  const x0 = hood.host.x0 - 6;
  const x1 = hood.host.x1 + 6;
  const z0 = -hood.courtDepth;
  const asphalt = disposer.track(
    new THREE.MeshStandardMaterial({
      map: disposer.track(asphaltTexture((x1 - x0) / 6, hood.courtDepth / 6)),
      roughness: 0.92,
    }),
  );
  const court = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(x1 - x0, hood.courtDepth)), asphalt);
  court.rotation.x = -Math.PI / 2;
  court.position.set((x0 + x1) / 2, GROUND_Y + 0.01, z0 / 2);
  court.receiveShadow = true;
  scene.add(court);
  const lines: Array<{ material: THREE.Material; x: number; z: number; sx: number; sz: number }> = [];
  addStallLines(lines, disposer, shell);
  drawLines(scene, disposer, lines, 0.02);
}

function addStallLines(
  lines: Array<{ material: THREE.Material; x: number; z: number; sx: number; sz: number }>,
  disposer: Disposer,
  shell: BuildingShell,
): void {
  const yellow = disposer.track(new THREE.MeshBasicMaterial({ color: 0xe5b80b }));
  // Trailer stalls: a line between every pair of doors, out into the court.
  const stallEdges = new Set<number>();
  shell.docks.forEach((x, index) => {
    const next = shell.docks[index + 1];
    stallEdges.add(index === 0 ? x - 2.6 : x - (x - (shell.docks[index - 1] ?? x)) / 2);
    if (next === undefined) stallEdges.add(x + 2.6);
  });
  for (const x of stallEdges) lines.push({ material: yellow, x, z: -9, sx: 0.14, sz: 16 });
}

function drawLines(
  scene: THREE.Scene,
  disposer: Disposer,
  lines: ReadonlyArray<{ material: THREE.Material; x: number; z: number; sx: number; sz: number }>,
  lift = 0.01,
): void {
  const lineGeometry = disposer.track(new THREE.PlaneGeometry(1, 1));
  for (const line of lines) {
    const mesh = new THREE.Mesh(lineGeometry, line.material);
    mesh.rotation.x = -Math.PI / 2;
    mesh.scale.set(line.sx, line.sz, 1);
    mesh.position.set(line.x, GROUND_Y + lift + 0.005, line.z);
    scene.add(mesh);
  }
}

/** Slab edge, warehouse floor and the staging paint. */
function addFloor(scene: THREE.Scene, disposer: Disposer, shell: BuildingShell): void {
  const width = shell.width;
  const depth = shell.depth;
  // Building slab edge, visible from the yard below the dock doors.
  const slab = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(width, -GROUND_Y, depth)),
    disposer.track(new THREE.MeshStandardMaterial({ color: 0x8c8e8f, roughness: 0.9 })),
  );
  slab.position.set(width / 2, GROUND_Y / 2, depth / 2);
  slab.receiveShadow = true;
  scene.add(slab);

  const floor = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(width, depth)),
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(concreteTexture(width / 6, depth / 6)),
        roughness: 0.42,
        metalness: 0.05,
      }),
    ),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(width / 2, 0.002, depth / 2);
  floor.receiveShadow = true;
  scene.add(floor);

  const paint = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(width, FLOOR_MARKS.depth)),
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(stagingFloorTexture(width, FLOOR_MARKS.depth, shell.docks, DOOR_WIDTH, FLOOR_MARKS)),
        transparent: true,
        roughness: 0.6,
        polygonOffset: true,
        polygonOffsetFactor: -2,
      }),
    ),
  );
  paint.rotation.x = -Math.PI / 2;
  paint.position.set(width / 2, 0.006, FLOOR_MARKS.depth / 2);
  paint.receiveShadow = true;
  scene.add(paint);

  // Pedestrian lanes along both side walls, from the dock wall to the back of the building.
  const laneLength = Math.max(depth - 0.6, 1);
  const walkway = disposer.track(
    new THREE.MeshStandardMaterial({
      map: disposer.track(walkwayTexture(laneLength / 8)),
      roughness: 0.6,
      polygonOffset: true,
      polygonOffsetFactor: -3,
    }),
  );
  const laneGeometry = disposer.track(new THREE.PlaneGeometry(1.5, laneLength));
  for (const x of [1.05, width - 1.05]) {
    const lane = new THREE.Mesh(laneGeometry, walkway);
    lane.rotation.x = -Math.PI / 2;
    lane.position.set(x, 0.008, depth / 2);
    lane.receiveShadow = true;
    scene.add(lane);
  }
}

function addFence(scene: THREE.Scene, disposer: Disposer, x0: number, x1: number, z0: number, z1: number): void {
  const post = disposer.track(new THREE.CylinderGeometry(0.05, 0.05, 2.2, 8));
  const postMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ color: 0x5b636c, roughness: 0.5, metalness: 0.6 }),
  );
  const mesh = disposer.track(
    new THREE.MeshStandardMaterial({
      map: disposer.track(
        canvasTexture(
          64,
          64,
          (context, width, height) => {
            context.clearRect(0, 0, width, height);
            context.strokeStyle = "rgba(170,178,186,0.9)";
            context.lineWidth = 2;
            context.beginPath();
            context.moveTo(0, 0);
            context.lineTo(width, height);
            context.moveTo(width, 0);
            context.lineTo(0, height);
            context.stroke();
          },
          { repeat: [1, 1] },
        ),
      ),
      transparent: true,
      alphaTest: 0.2,
      side: THREE.DoubleSide,
      roughness: 0.6,
      metalness: 0.5,
    }),
  );
  const edges: Array<[number, number, number, number]> = [
    [x0, z0, x1, z0],
    [x0, z0, x0, z1],
    [x1, z0, x1, z1],
    [x0, z1, x1, z1],
  ];
  const points: Array<{ x: number; z: number }> = [];
  for (const [ax, az, bx, bz] of edges) {
    const length = Math.hypot(bx - ax, bz - az);
    const steps = Math.max(1, Math.round(length / 3));
    for (let step = 0; step <= steps; step += 1) {
      points.push({ x: ax + ((bx - ax) * step) / steps, z: az + ((bz - az) * step) / steps });
    }
    const panel = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(length, 2)), mesh);
    const texture = (mesh.map as THREE.Texture).clone();
    texture.repeat.set(length / 0.25, 2 / 0.25);
    texture.needsUpdate = true;
    panel.material = disposer.track(mesh.clone());
    (panel.material as THREE.MeshStandardMaterial).map = disposer.track(texture);
    panel.position.set((ax + bx) / 2, GROUND_Y + 1.05, (az + bz) / 2);
    panel.rotation.y = Math.atan2(-(bz - az), bx - ax);
    scene.add(panel);
  }
  const posts = new THREE.InstancedMesh(post, postMaterial, points.length);
  const dummy = new THREE.Object3D();
  points.forEach((point, index) => place(posts, index, dummy, point.x, GROUND_Y + 1.1, point.z, 0));
  commit(posts);
  scene.add(posts);
}

function addLightPoles(scene: THREE.Scene, disposer: Disposer, x0: number, x1: number, keepClearX: number): void {
  const pole = disposer.track(new THREE.CylinderGeometry(0.1, 0.14, 9, 10));
  const arm = disposer.track(new THREE.BoxGeometry(0.1, 0.1, 1.6));
  const head = disposer.track(new THREE.BoxGeometry(0.5, 0.16, 0.9));
  const metal = disposer.track(new THREE.MeshStandardMaterial({ color: 0x4b525a, roughness: 0.45, metalness: 0.7 }));
  const glow = disposer.track(new THREE.MeshBasicMaterial({ color: 0xfff4d6 }));
  for (let x = x0 + 8; x < x1 - 4; x += 20) {
    // Leave the exterior camera a clear line of sight.
    if (Math.abs(x - keepClearX) < 7) continue;
    const group = new THREE.Group();
    const stem = new THREE.Mesh(pole, metal);
    stem.position.y = 4.5;
    const reach = new THREE.Mesh(arm, metal);
    reach.position.set(0, 8.9, 0.75);
    const lamp = new THREE.Mesh(head, metal);
    lamp.position.set(0, 8.85, 1.45);
    const bulb = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(0.42, 0.8)), glow);
    bulb.rotation.x = Math.PI / 2;
    bulb.position.set(0, 8.76, 1.45);
    group.add(stem, reach, lamp, bulb);
    group.position.set(x, GROUND_Y, -40.5);
    stem.castShadow = true;
    scene.add(group);
  }
}

function addTrees(
  scene: THREE.Scene,
  disposer: Disposer,
  x0: number,
  x1: number,
  z0: number,
  z1: number,
): void {
  const random = seeded(97);
  const trunk = disposer.track(new THREE.CylinderGeometry(0.16, 0.22, 2.4, 7));
  const crown = disposer.track(new THREE.IcosahedronGeometry(1.6, 1));
  const bark = disposer.track(new THREE.MeshStandardMaterial({ color: 0x5a4330, roughness: 0.9 }));
  const leaves = [0x3f6b34, 0x4c7a3a, 0x355f2c].map((color) =>
    disposer.track(new THREE.MeshStandardMaterial({ color, roughness: 0.85, flatShading: true })),
  );
  const spots: Array<[number, number]> = [];
  for (let x = x0 - 6; x <= x1 + 6; x += 9) {
    spots.push([x, z0 - 5]);
    spots.push([x, z1 + 5]);
  }
  for (let z = z0; z <= z1; z += 10) {
    spots.push([x0 - 5, z]);
    spots.push([x1 + 5, z]);
  }
  for (const [x, z] of spots) {
    const group = new THREE.Group();
    const stem = new THREE.Mesh(trunk, bark);
    stem.position.y = 1.2;
    const scale = 0.8 + random() * 0.6;
    const top = new THREE.Mesh(crown, leaves[Math.floor(random() * leaves.length)] ?? leaves[0]);
    top.position.y = 3.2;
    top.scale.set(scale, scale * 1.15, scale);
    const side = new THREE.Mesh(crown, leaves[Math.floor(random() * leaves.length)] ?? leaves[0]);
    side.position.set(0.6, 2.6, 0.3);
    side.scale.setScalar(scale * 0.7);
    group.add(stem, top, side);
    top.castShadow = true;
    group.position.set(x + (random() - 0.5) * 3, GROUND_Y, z + (random() - 0.5) * 3);
    scene.add(group);
  }
}

function addParkedCars(scene: THREE.Scene, disposer: Disposer): void {
  const colors = [0xd8dde2, 0x1f2933, 0x8a1c1c, 0x2d4f7c, 0x6b7280, 0xf3f4f6, 0x374151];
  const parts = carParts(disposer);
  let index = 0;
  for (let row = 0; row < 2; row += 1) {
    for (let stall = 0; stall < 6; stall += 1) {
      if ((row * 6 + stall) % 4 === 3) continue;
      const color = colors[index % colors.length] ?? 0xd8dde2;
      const car = buildCar(parts, disposer, color);
      car.position.set(-29 + stall * 3, GROUND_Y, -18 + row * 7);
      car.rotation.y = row === 0 ? 0 : Math.PI;
      scene.add(car);
      index += 1;
    }
  }
  // Guard house at the gate.
  const booth = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(3, 2.7, 2.6)),
    disposer.track(new THREE.MeshStandardMaterial({ color: 0xe7e9eb, roughness: 0.7 })),
  );
  booth.position.set(-22, GROUND_Y + 1.35, -42.5);
  booth.castShadow = true;
  const cap = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(3.6, 0.25, 3.2)),
    disposer.track(new THREE.MeshStandardMaterial({ color: PILLAR, roughness: 0.6 })),
  );
  cap.position.set(-22, GROUND_Y + 2.8, -42.5);
  scene.add(booth, cap);
}

/* ---------------------------------------------------------------- building */

function addBuilding(
  scene: THREE.Scene,
  disposer: Disposer,
  layout: WarehouseLayout,
  shell: BuildingShell,
): Wall[] {
  const width = shell.width;
  const depth = shell.depth;
  const top = shell.roofY + 0.7;
  const height = top - GROUND_Y;
  const thickness = 0.3;
  const walls: Wall[] = [];
  const pillarMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ color: PILLAR, roughness: 0.5, metalness: 0.35 }),
  );
  const copingMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ color: 0x27323f, roughness: 0.5, metalness: 0.3 }),
  );

  const wallMaterial = (length: number) =>
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(wallPanelTexture(length / 4, 1)),
        roughness: 0.62,
        metalness: 0.12,
      }),
    );

  // Front wall with the dock openings cut out.
  const outline = new THREE.Shape();
  outline.moveTo(0, GROUND_Y);
  outline.lineTo(width, GROUND_Y);
  outline.lineTo(width, top);
  outline.lineTo(0, top);
  outline.closePath();
  for (const x of shell.docks) {
    const hole = new THREE.Path();
    hole.moveTo(x - DOOR_WIDTH / 2, 0);
    hole.lineTo(x - DOOR_WIDTH / 2, DOOR_HEIGHT);
    hole.lineTo(x + DOOR_WIDTH / 2, DOOR_HEIGHT);
    hole.lineTo(x + DOOR_WIDTH / 2, 0);
    hole.closePath();
    outline.holes.push(hole);
  }
  const frontGeometry = disposer.track(
    new THREE.ExtrudeGeometry(outline, { depth: thickness, bevelEnabled: false }),
  );
  const frontMaterial = disposer.track(
    new THREE.MeshStandardMaterial({
      map: disposer.track(wallPanelTexture(0.25, 1 / height)),
      roughness: 0.62,
      metalness: 0.12,
    }),
  );
  const front = new THREE.Mesh(frontGeometry, frontMaterial);
  front.position.set(0, 0, -thickness);
  front.receiveShadow = true;
  scene.add(front);
  const frontDecor = new THREE.Group();
  scene.add(frontDecor);
  addDockExterior(frontDecor, disposer, shell);
  walls.push({
    material: frontMaterial,
    decor: frontDecor,
    point: new THREE.Vector3(0, 0, -thickness),
    normal: new THREE.Vector3(0, 0, -1),
  });

  const specs = [
    {
      size: [thickness, height, depth + thickness * 2] as const,
      position: [-thickness / 2, GROUND_Y + height / 2, depth / 2] as const,
      length: depth,
      normal: new THREE.Vector3(-1, 0, 0),
      point: new THREE.Vector3(-thickness, 0, 0),
      pillars: (step: number) => ({ x: -thickness - 0.12, z: step }),
      along: depth,
    },
    {
      size: [thickness, height, depth + thickness * 2] as const,
      position: [width + thickness / 2, GROUND_Y + height / 2, depth / 2] as const,
      length: depth,
      normal: new THREE.Vector3(1, 0, 0),
      point: new THREE.Vector3(width + thickness, 0, 0),
      pillars: (step: number) => ({ x: width + thickness + 0.12, z: step }),
      along: depth,
    },
    {
      size: [width + thickness * 2, height, thickness] as const,
      position: [width / 2, GROUND_Y + height / 2, depth + thickness / 2] as const,
      length: width,
      normal: new THREE.Vector3(0, 0, 1),
      point: new THREE.Vector3(0, 0, depth + thickness),
      pillars: (step: number) => ({ x: step, z: depth + thickness + 0.12 }),
      along: width,
    },
  ];
  for (const spec of specs) {
    const material = wallMaterial(spec.length);
    const mesh = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(...spec.size)), material);
    mesh.position.set(...spec.position);
    mesh.receiveShadow = true;
    scene.add(mesh);
    const decor = new THREE.Group();
    scene.add(decor);
    const count = Math.floor(spec.along / 7.5) + 1;
    const pillar = disposer.track(new THREE.BoxGeometry(0.42, height, 0.42));
    const pillars = new THREE.InstancedMesh(pillar, pillarMaterial, count);
    const dummy = new THREE.Object3D();
    for (let index = 0; index < count; index += 1) {
      const p = spec.pillars((spec.along * index) / Math.max(count - 1, 1));
      place(pillars, index, dummy, p.x, GROUND_Y + height / 2, p.z, 0);
    }
    commit(pillars);
    decor.add(pillars);
    walls.push({ material, decor, point: spec.point, normal: spec.normal });
  }

  // Front pilasters between doors and the coping on every wall top.
  const frontPillars: number[] = [0, width];
  shell.docks.forEach((x, index) => {
    const next = shell.docks[index + 1];
    if (next !== undefined && next - x > DOOR_WIDTH + 1.4) frontPillars.push((x + next) / 2);
  });
  const pillarGeometry = disposer.track(new THREE.BoxGeometry(0.45, height, 0.45));
  const pillarMesh = new THREE.InstancedMesh(pillarGeometry, pillarMaterial, frontPillars.length);
  const dummy = new THREE.Object3D();
  frontPillars.forEach((x, index) => place(pillarMesh, index, dummy, x, GROUND_Y + height / 2, -thickness - 0.15, 0));
  commit(pillarMesh);
  frontDecor.add(pillarMesh);

  const coping = [
    { size: [width + 1, 0.45, 0.7], at: [width / 2, top, -thickness / 2], decor: frontDecor },
    { size: [0.7, 0.45, depth + 1], at: [-thickness / 2, top, depth / 2], decor: walls[1]?.decor },
    { size: [0.7, 0.45, depth + 1], at: [width + thickness / 2, top, depth / 2], decor: walls[2]?.decor },
    { size: [width + 1, 0.45, 0.7], at: [width / 2, top, depth + thickness / 2], decor: walls[3]?.decor },
  ] as const;
  for (const item of coping) {
    const mesh = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(...item.size)), copingMaterial);
    mesh.position.set(...item.at);
    (item.decor ?? scene).add(mesh);
  }

  // Facade sign over the docks.
  const sign = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(10, 1.6)),
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(
          brandedSignTexture({ text: "CENTRO DE DISTRIBUCIÓN", width: 1280, height: 205 }),
        ),
        roughness: 0.5,
      }),
    ),
  );
  sign.position.set(Math.min(width * 0.5, width - 6), shell.roofY - 1.2, -thickness - 0.42);
  sign.rotation.y = Math.PI;
  frontDecor.add(sign);
  void layout;
  return walls;
}

function addDockExterior(group: THREE.Group, disposer: Disposer, shell: BuildingShell): void {
  const seal = disposer.track(new THREE.MeshStandardMaterial({ color: 0x15181c, roughness: 0.9 }));
  const bumper = disposer.track(new THREE.MeshStandardMaterial({ color: 0x0f1113, roughness: 0.8 }));
  const doorMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ map: disposer.track(rollDoorTexture()), roughness: 0.45, metalness: 0.45 }),
  );
  const lampGlow = disposer.track(new THREE.MeshBasicMaterial({ color: 0xfff1cc }));
  const lampBody = disposer.track(new THREE.MeshStandardMaterial({ color: 0x30363d, metalness: 0.6, roughness: 0.4 }));
  const sidePad = disposer.track(new THREE.BoxGeometry(0.4, DOOR_HEIGHT + 0.5, 0.7));
  const headPad = disposer.track(new THREE.BoxGeometry(DOOR_WIDTH + 0.8, 0.55, 0.8));
  const block = disposer.track(new THREE.BoxGeometry(0.3, 0.45, 0.22));
  const doorGeometry = disposer.track(new THREE.BoxGeometry(DOOR_WIDTH, 1, 0.08));
  const badge = disposer.track(new THREE.PlaneGeometry(0.9, 0.55));

  shell.docks.forEach((x, index) => {
    const docked = shell.docked.has(index);
    const open = docked || index === shell.tourDock || index === shell.arrivalDock;
    for (const side of [-1, 1]) {
      const pad = new THREE.Mesh(sidePad, seal);
      pad.position.set(x + side * (DOOR_WIDTH / 2 + 0.2), (DOOR_HEIGHT + 0.5) / 2 - 0.1, -0.65);
      const stop = new THREE.Mesh(block, bumper);
      stop.position.set(x + side * 1.1, -0.3, -0.42);
      group.add(pad, stop);
    }
    const head = new THREE.Mesh(headPad, seal);
    head.position.set(x, DOOR_HEIGHT + 0.25, -0.7);
    group.add(head);

    // Roll-up door: closed fills the opening, open leaves a coil at the top.
    const doorHeight = open ? 0.55 : DOOR_HEIGHT;
    const door = new THREE.Mesh(doorGeometry, doorMaterial);
    door.scale.y = doorHeight;
    door.position.set(x, DOOR_HEIGHT - doorHeight / 2, -0.12);
    group.add(door);

    const plate = new THREE.Mesh(
      badge,
      disposer.track(
        new THREE.MeshStandardMaterial({
          map: disposer.track(
            signTexture(String(index + 1).padStart(2, "0"), {
              background: "#0A0A0A",
              color: "#FDD402",
              border: "#FDD402",
            }),
          ),
          roughness: 0.5,
        }),
      ),
    );
    plate.position.set(x, DOOR_HEIGHT + 0.95, -0.34);
    plate.rotation.y = Math.PI;
    group.add(plate);

    const lamp = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(0.5, 0.2, 0.4)), lampBody);
    lamp.position.set(x + DOOR_WIDTH / 2 + 0.7, DOOR_HEIGHT + 0.4, -0.5);
    const glow = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(0.4, 0.3)), lampGlow);
    glow.rotation.x = Math.PI / 2;
    glow.position.set(lamp.position.x, lamp.position.y - 0.11, lamp.position.z);
    group.add(lamp, glow);
  });
}

function addCeiling(
  scene: THREE.Scene,
  disposer: Disposer,
  layout: WarehouseLayout,
  shell: BuildingShell,
): THREE.Group {
  const group = new THREE.Group();
  group.name = "ceiling";
  const width = shell.width;
  const depth = shell.depth;
  const roof = shell.roofY;
  const deck = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(width, depth)),
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(ceilingTexture(width / 2, depth / 2)),
        roughness: 0.7,
        metalness: 0.3,
      }),
    ),
  );
  deck.rotation.x = Math.PI / 2;
  deck.position.set(width / 2, roof, depth / 2);
  group.add(deck);

  const steel = disposer.track(
    new THREE.MeshStandardMaterial({ color: STEEL_DARK, roughness: 0.5, metalness: 0.6 }),
  );
  const trussSpacing = 7.5;
  const trusses: number[] = [];
  for (let z = trussSpacing / 2; z < depth; z += trussSpacing) trusses.push(z);
  const chord = disposer.track(new THREE.BoxGeometry(width, 0.14, 0.16));
  const web = disposer.track(new THREE.BoxGeometry(0.06, 1, 0.06));
  const chords = new THREE.InstancedMesh(chord, steel, trusses.length * 2);
  const webCount = Math.ceil(width / 1.4) + 1;
  const webs = new THREE.InstancedMesh(web, steel, trusses.length * webCount);
  const dummy = new THREE.Object3D();
  const bottom = roof - 1.15;
  const top = roof - 0.12;
  let webIndex = 0;
  trusses.forEach((z, index) => {
    place(chords, index * 2, dummy, width / 2, bottom, z, 0);
    place(chords, index * 2 + 1, dummy, width / 2, top, z, 0);
    for (let step = 0; step < webCount; step += 1) {
      const x0 = step * 1.4;
      const x1 = Math.min(x0 + 1.4, width);
      const a = new THREE.Vector3(x0, step % 2 === 0 ? bottom : top, z);
      const b = new THREE.Vector3(x1, step % 2 === 0 ? top : bottom, z);
      placeSegment(webs, webIndex, dummy, a, b);
      webIndex += 1;
    }
  });
  webs.count = webIndex;
  commit(chords);
  commit(webs);
  group.add(chords, webs);

  // LED high-bay fixtures over each lane, between the trusses.
  const glow = disposer.track(new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false }));
  const housing = disposer.track(
    new THREE.MeshStandardMaterial({ color: 0x9aa3ad, roughness: 0.4, metalness: 0.6 }),
  );
  const columns: number[] = [];
  for (const aisle of layout.aisles) columns.push(aisle.origin.x - 2.3);
  if (columns.length === 0) for (let x = 6; x < width; x += 6) columns.push(x);
  columns.push(width / 2);
  const rows: number[] = [];
  for (let z = trussSpacing; z < depth - 1; z += trussSpacing) rows.push(z);
  const fixtures = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(0.45, 0.08, 1.6)),
    housing,
    columns.length * rows.length,
  );
  const panels = new THREE.InstancedMesh(
    disposer.track(new THREE.PlaneGeometry(0.36, 1.5)),
    glow,
    columns.length * rows.length,
  );
  let fixtureIndex = 0;
  for (const x of columns) {
    for (const z of rows) {
      place(fixtures, fixtureIndex, dummy, x, roof - 1.4, z, 0);
      dummy.position.set(x, roof - 1.45, z);
      dummy.rotation.set(Math.PI / 2, 0, 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      panels.setMatrixAt(fixtureIndex, dummy.matrix);
      fixtureIndex += 1;
    }
  }
  commit(fixtures);
  commit(panels);
  group.add(fixtures, panels);
  group.visible = false;
  scene.add(group);
  return group;
}

function addDockInterior(
  scene: THREE.Scene,
  disposer: Disposer,
  layout: WarehouseLayout,
  shell: BuildingShell,
): void {
  const plate = disposer.track(
    new THREE.MeshStandardMaterial({ color: 0x6f7780, roughness: 0.35, metalness: 0.75 }),
  );
  const yellow = disposer.track(new THREE.MeshStandardMaterial({ color: SAFETY, roughness: 0.4, metalness: 0.2 }));
  const dark = disposer.track(new THREE.MeshStandardMaterial({ color: 0x1b1d20, roughness: 0.6 }));
  const leveler = disposer.track(new THREE.BoxGeometry(2.3, 0.05, 2.1));
  const bollard = disposer.track(new THREE.CylinderGeometry(0.11, 0.11, 1.1, 14));
  const band = disposer.track(new THREE.CylinderGeometry(0.115, 0.115, 0.12, 14));
  const rail = disposer.track(new THREE.BoxGeometry(0.08, 0.08, 1.8));
  const badge = disposer.track(new THREE.PlaneGeometry(0.8, 0.5));

  shell.docks.forEach((x, index) => {
    const pad = new THREE.Mesh(leveler, plate);
    pad.position.set(x, 0.03, 1.1);
    pad.receiveShadow = true;
    scene.add(pad);
    for (const side of [-1, 1]) {
      const post = new THREE.Mesh(bollard, yellow);
      post.position.set(x + side * (DOOR_WIDTH / 2 + 0.35), 0.55, 0.45);
      post.castShadow = true;
      const stripe = new THREE.Mesh(band, dark);
      stripe.position.set(post.position.x, 0.8, post.position.z);
      const guard = new THREE.Mesh(rail, yellow);
      guard.position.set(x + side * (DOOR_WIDTH / 2 + 0.35), 0.75, 1.5);
      scene.add(post, stripe, guard);
    }
    const plateSign = new THREE.Mesh(
      badge,
      disposer.track(
        new THREE.MeshStandardMaterial({
          map: disposer.track(
            signTexture(String(index + 1).padStart(2, "0"), {
              background: "#0A0A0A",
              color: "#FDD402",
              border: "#FDD402",
            }),
          ),
          roughness: 0.5,
        }),
      ),
    );
    plateSign.position.set(x, DOOR_HEIGHT + 0.7, 0.03);
    scene.add(plateSign);
  });

  // Area boards over the inbound and outbound halves of the dock wall.
  const firstDock = shell.docks[0] ?? 4;
  const lastDock = shell.docks[shell.docks.length - 1] ?? shell.width - 4;
  const middle = (firstDock + lastDock) / 2;
  for (const area of [
    { text: "RECEPCIÓN", x: (firstDock + middle) / 2 },
    { text: "DESPACHO", x: (middle + lastDock) / 2 },
  ]) {
    const board = new THREE.Mesh(
      disposer.track(new THREE.PlaneGeometry(5.6, 1.2)),
      disposer.track(
        new THREE.MeshStandardMaterial({
          map: disposer.track(brandedSignTexture({ text: area.text, width: 960, height: 206 })),
          roughness: 0.5,
        }),
      ),
    );
    board.position.set(area.x, Math.min(shell.roofY - 1.8, DOOR_HEIGHT + 2.1), 0.05);
    scene.add(board);
  }
  void layout;
}

/** Pallets waiting in the staging squares, plus stacks of empty pallets. */
function addStagingLoads(scene: THREE.Scene, disposer: Disposer, shell: BuildingShell): void {
  const random = seeded(131);
  const spots: Array<{ x: number; z: number; layers: number }> = [];
  for (const x of shell.docks) {
    for (const row of [0, 1]) {
      if (random() < 0.42) continue;
      spots.push({ x: x + (random() - 0.5) * 0.25, z: 4.05 + row * 2.6, layers: 1 + Math.floor(random() * 4) });
    }
  }
  if (spots.length === 0) return;
  const pallet = disposer.track(new THREE.BoxGeometry(1.0, PALLET_THICKNESS, 1.2));
  const palletMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ map: disposer.track(palletTexture()), roughness: 0.85 }),
  );
  const carton = disposer.track(new THREE.BoxGeometry(0.98, CARTON_LAYER_HEIGHT - 0.01, 1.16));
  const cartonMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ map: disposer.track(cartonTexture()), roughness: 0.82 }),
  );
  const empties = shell.docks.filter((_, index) => index % 4 === 2).length;
  const pallets = new THREE.InstancedMesh(pallet, palletMaterial, spots.length + empties * 7);
  const loads = new THREE.InstancedMesh(
    carton,
    cartonMaterial,
    spots.reduce((sum, spot) => sum + spot.layers, 0),
  );
  const dummy = new THREE.Object3D();
  let palletIndex = 0;
  let loadIndex = 0;
  for (const spot of spots) {
    place(pallets, palletIndex, dummy, spot.x, PALLET_THICKNESS / 2, spot.z, 0);
    palletIndex += 1;
    for (let layer = 0; layer < spot.layers; layer += 1) {
      const y = PALLET_THICKNESS + CARTON_LAYER_HEIGHT / 2 + layer * CARTON_LAYER_HEIGHT;
      place(loads, loadIndex, dummy, spot.x, y, spot.z, (random() - 0.5) * 0.05);
      loadIndex += 1;
    }
  }
  shell.docks.forEach((x, index) => {
    if (index % 4 !== 2) return;
    for (let level = 0; level < 7; level += 1) {
      place(pallets, palletIndex, dummy, x + 2.1, PALLET_THICKNESS / 2 + level * PALLET_THICKNESS, 8.8, 0.02 * level);
      palletIndex += 1;
    }
  });
  pallets.count = palletIndex;
  for (const mesh of [pallets, loads]) {
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    commit(mesh);
    scene.add(mesh);
  }
}

/* ---------------------------------------------------------------- vehicles */

type TruckParts = {
  wheel: THREE.CylinderGeometry;
  rubber: THREE.MeshStandardMaterial;
  rim: THREE.MeshStandardMaterial;
  chassis: THREE.MeshStandardMaterial;
  glass: THREE.MeshStandardMaterial;
  chrome: THREE.MeshStandardMaterial;
  rear: THREE.MeshStandardMaterial;
  white: THREE.MeshStandardMaterial;
  headlight: THREE.MeshBasicMaterial;
  shadow: THREE.MeshBasicMaterial;
};

function truckParts(disposer: Disposer): TruckParts {
  return {
    wheel: disposer.track(new THREE.CylinderGeometry(0.52, 0.52, 0.32, 18)),
    rubber: disposer.track(new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.9 })),
    rim: disposer.track(new THREE.MeshStandardMaterial({ color: 0xb8bec5, roughness: 0.3, metalness: 0.85 })),
    chassis: disposer.track(new THREE.MeshStandardMaterial({ color: 0x22262b, roughness: 0.7, metalness: 0.4 })),
    glass: disposer.track(
      new THREE.MeshStandardMaterial({ color: 0x0d1621, roughness: 0.08, metalness: 0.9, envMapIntensity: 1.4 }),
    ),
    chrome: disposer.track(new THREE.MeshStandardMaterial({ color: 0xd9dde2, roughness: 0.15, metalness: 1 })),
    rear: disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(
          canvasTexture(256, 256, (context, width, height) => {
            context.fillStyle = "#e6e6e2";
            context.fillRect(0, 0, width, height);
            context.fillStyle = "#8f959b";
            context.fillRect(width / 2 - 2, 0, 4, height);
            for (const x of [width * 0.22, width * 0.4, width * 0.6, width * 0.78]) {
              context.fillRect(x - 3, 10, 6, height - 20);
            }
            context.fillStyle = "#c0392b";
            context.fillRect(6, height - 22, width - 12, 10);
          }),
        ),
        roughness: 0.5,
        metalness: 0.2,
      }),
    ),
    white: disposer.track(new THREE.MeshStandardMaterial({ color: 0xf0f0ec, roughness: 0.55, metalness: 0.15 })),
    headlight: disposer.track(new THREE.MeshBasicMaterial({ color: 0xfff6dd })),
    shadow: disposer.track(
      new THREE.MeshBasicMaterial({
        map: disposer.track(
          canvasTexture(128, 128, (context, width, height) => {
            const gradient = context.createRadialGradient(width / 2, height / 2, 4, width / 2, height / 2, width / 2);
            gradient.addColorStop(0, "rgba(0,0,0,0.55)");
            gradient.addColorStop(1, "rgba(0,0,0,0)");
            context.fillStyle = gradient;
            context.fillRect(0, 0, width, height);
          }),
        ),
        transparent: true,
        depthWrite: false,
      }),
    ),
  };
}

/** Local frame: rear of the trailer at the origin, the truck points toward -Z. */
function buildTruck(
  parts: TruckParts,
  disposer: Disposer,
  options: { cab: number; livery: QuickLivery; tractor: boolean; trailer: boolean },
): THREE.Group {
  const group = new THREE.Group();
  const wheelAt = (x: number, z: number) => {
    const tire = new THREE.Mesh(parts.wheel, parts.rubber);
    tire.rotation.z = Math.PI / 2;
    tire.position.set(x, 0.52, z);
    const hub = new THREE.Mesh(disposer.track(new THREE.CylinderGeometry(0.3, 0.3, 0.34, 12)), parts.rim);
    hub.rotation.z = Math.PI / 2;
    hub.position.set(x, 0.52, z);
    group.add(tire, hub);
  };

  let length = 0;
  if (options.trailer) {
    const side = disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(quickTrailerTexture(options.livery)),
        roughness: 0.5,
        metalness: 0.15,
      }),
    );
    const box = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(2.55, 2.9, 13.6)), [
      side,
      side,
      parts.white,
      parts.chassis,
      parts.rear,
      parts.white,
    ]);
    box.position.set(0, 1.3 + 1.45, -6.8);
    box.castShadow = true;
    const rail = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(1.1, 0.3, 12.6)), parts.chassis);
    rail.position.set(0, 1.1, -6.6);
    const bumper = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(2.3, 0.18, 0.15)), parts.chassis);
    bumper.position.set(0, 0.85, -0.1);
    group.add(box, rail, bumper);
    for (const z of [-1.3, -2.6]) {
      for (const x of [-1.0, -0.66, 0.66, 1.0]) wheelAt(x, z);
    }
    if (!options.tractor) {
      for (const x of [-0.8, 0.8]) {
        const leg = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(0.12, 1.1, 0.12)), parts.chassis);
        leg.position.set(x, 0.55, -11.2);
        group.add(leg);
      }
    }
    length = 13.6;
  }

  if (options.tractor) {
    const paint = disposer.track(new THREE.MeshStandardMaterial({ color: options.cab, roughness: 0.32, metalness: 0.45 }));
    const base = options.trailer ? -11.4 : 0;
    const frame = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(1.1, 0.35, 6.6)), parts.chassis);
    frame.position.set(0, 1.0, base - 3.2);
    const cab = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(2.5, 2.5, 2.3)), paint);
    cab.position.set(0, 2.55, base - 4.9);
    cab.castShadow = true;
    const fairing = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(2.45, 0.8, 1.9)), paint);
    fairing.position.set(0, 4.15, base - 4.7);
    const hood = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(2.3, 1.35, 1.5)), paint);
    hood.position.set(0, 1.85, base - 6.75);
    hood.castShadow = true;
    const grille = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(1.3, 1.0, 0.06)), parts.chrome);
    grille.position.set(0, 1.85, base - 7.52);
    const bumper = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(2.5, 0.35, 0.3)), parts.chrome);
    bumper.position.set(0, 1.0, base - 7.6);
    const windshield = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(2.25, 0.95)), parts.glass);
    windshield.position.set(0, 3.15, base - 6.06);
    windshield.rotation.y = Math.PI;
    for (const sideSign of [-1, 1]) {
      const window = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(1.1, 0.8)), parts.glass);
      window.position.set(sideSign * 1.26, 3.15, base - 5.35);
      window.rotation.y = sideSign * (Math.PI / 2);
      const mirror = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(0.08, 0.5, 0.2)), parts.chassis);
      mirror.position.set(sideSign * 1.5, 3.0, base - 6.0);
      const stack = new THREE.Mesh(disposer.track(new THREE.CylinderGeometry(0.09, 0.09, 2.6, 10)), parts.chrome);
      stack.position.set(sideSign * 1.1, 3.4, base - 3.6);
      const tank = new THREE.Mesh(disposer.track(new THREE.CylinderGeometry(0.33, 0.33, 1.3, 14)), parts.chrome);
      tank.rotation.x = Math.PI / 2;
      tank.position.set(sideSign * 0.95, 0.95, base - 3.1);
      // Quick logo on each door.
      const decal = new THREE.Mesh(
        disposer.track(new THREE.PlaneGeometry(1.4, 0.35)),
        disposer.track(
          new THREE.MeshStandardMaterial({
            map: disposer.track(quickDecalTexture(options.cab === CAB_WHITE ? "white" : "black")),
            transparent: true,
            roughness: 0.4,
          }),
        ),
      );
      decal.position.set(sideSign * 1.26, 2.05, base - 4.9);
      decal.rotation.y = sideSign * (Math.PI / 2);
      group.add(decal);
      const lamp = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(0.32, 0.18)), parts.headlight);
      lamp.position.set(sideSign * 0.95, 1.45, base - 7.53);
      lamp.rotation.y = Math.PI;
      group.add(window, mirror, stack, tank, lamp);
    }
    group.add(frame, cab, fairing, hood, grille, bumper, windshield);
    for (const z of [base - 1.2, base - 2.5]) {
      for (const x of [-1.0, -0.66, 0.66, 1.0]) wheelAt(x, z);
    }
    wheelAt(-1.0, base - 6.6);
    wheelAt(1.0, base - 6.6);
    length = Math.max(length, -(base - 7.8));
  }

  const blob = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(3.6, length + 1.4)), parts.shadow);
  blob.rotation.x = -Math.PI / 2;
  blob.position.set(0, 0.03, -length / 2);
  group.add(blob);
  return group;
}

type CarParts = { body: THREE.BoxGeometry; cabin: THREE.BoxGeometry; wheel: THREE.CylinderGeometry; glass: THREE.MeshStandardMaterial; rubber: THREE.MeshStandardMaterial };

function carParts(disposer: Disposer): CarParts {
  return {
    body: disposer.track(new THREE.BoxGeometry(1.8, 0.65, 4.4)),
    cabin: disposer.track(new THREE.BoxGeometry(1.6, 0.6, 2.3)),
    wheel: disposer.track(new THREE.CylinderGeometry(0.34, 0.34, 0.24, 14)),
    glass: disposer.track(new THREE.MeshStandardMaterial({ color: 0x111a24, roughness: 0.1, metalness: 0.9 })),
    rubber: disposer.track(new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.9 })),
  };
}

function buildCar(parts: CarParts, disposer: Disposer, color: number): THREE.Group {
  const group = new THREE.Group();
  const paint = disposer.track(new THREE.MeshStandardMaterial({ color, roughness: 0.28, metalness: 0.55 }));
  const body = new THREE.Mesh(parts.body, paint);
  body.position.y = 0.68;
  body.castShadow = true;
  const cabin = new THREE.Mesh(parts.cabin, parts.glass);
  cabin.position.set(0, 1.28, 0.2);
  const roof = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(1.5, 0.06, 1.8)), paint);
  roof.position.set(0, 1.6, 0.25);
  group.add(body, cabin, roof);
  for (const [x, z] of [
    [-0.82, 1.35],
    [0.82, 1.35],
    [-0.82, -1.35],
    [0.82, -1.35],
  ] as const) {
    const wheel = new THREE.Mesh(parts.wheel, parts.rubber);
    wheel.rotation.z = Math.PI / 2;
    wheel.position.set(x, 0.34, z);
    group.add(wheel);
  }
  return group;
}

const CAB_BLACK = 0x141518;
const CAB_WHITE = 0xf1f1ee;
const CAB_GOLD = 0xe3a91a;

/** Every truck in the yard is a Quick truck: black, white and gold. */
const FLEET: ReadonlyArray<{ cab: number; livery: QuickLivery }> = [
  { cab: CAB_BLACK, livery: "black" },
  { cab: CAB_WHITE, livery: "white" },
  { cab: CAB_GOLD, livery: "black" },
  { cab: CAB_BLACK, livery: "white" },
];

function fleetAt(index: number): { cab: number; livery: QuickLivery } {
  return FLEET[index % FLEET.length] ?? { cab: CAB_BLACK, livery: "black" };
}

function addYardTraffic(
  scene: THREE.Scene,
  disposer: Disposer,
  layout: WarehouseLayout,
  shell: BuildingShell,
  movers: Mover[],
  hood: NeighborhoodBuild | null,
): void {
  const parts = truckParts(disposer);
  // Trailers backed into the docks; every other one still has its tractor.
  let fleetIndex = 0;
  shell.docks.forEach((x, index) => {
    if (!shell.docked.has(index)) return;
    const fleet = fleetAt(fleetIndex);
    fleetIndex += 1;
    const truck = buildTruck(parts, disposer, { ...fleet, tractor: index % 2 === 0, trailer: true });
    truck.position.set(x, GROUND_Y, -0.75);
    scene.add(truck);
  });

  // With the real neighborhood, traffic runs on the real streets around the site.
  if (hood) {
    hood.routes.forEach((route, index) => {
      const length = polylineLength(route);
      const truck = buildTruck(parts, disposer, { ...fleetAt(index + 2), tractor: true, trailer: index % 3 !== 2 });
      scene.add(truck);
      const speed = 7 + (index % 3);
      const offset = (index * 0.37) % 1;
      movers.push((seconds) => {
        // Out and back along the street, keeping to the right-hand lane.
        const travel = (seconds * speed + offset * length * 2) % (length * 2);
        const back = travel > length;
        const along = pointAlong(route, back ? length * 2 - travel : travel);
        const heading = back ? along.angle + Math.PI : along.angle;
        const dirX = Math.cos(heading);
        const dirZ = Math.sin(heading);
        truck.position.set(along.point.x - dirZ * 2.8, GROUND_Y + 0.04, along.point.y + dirX * 2.8);
        truck.rotation.y = Math.atan2(-dirX, -dirZ);
      });
    });
  }

  // Synthetic road along the fence when there is no real map.
  const x0 = hood ? hood.host.x0 + 4 : -40;
  const x1 = layout.building.width + 40;
  const laneZ = hood ? -Math.min(22, hood.courtDepth - 8) : -31;
  const lanes = [
    { z: -31, direction: 1, speed: 7.5, offset: 0 },
    { z: -31, direction: 1, speed: 7.5, offset: 0.5 },
    { z: -35, direction: -1, speed: 6.2, offset: 0.2 },
    { z: -35, direction: -1, speed: 6.2, offset: 0.72 },
  ];
  lanes.forEach((lane, index) => {
    if (hood) return;
    const fleet = fleetAt(index + 2);
    const truck = buildTruck(parts, disposer, { ...fleet, tractor: true, trailer: index !== 3 });
    truck.rotation.y = lane.direction > 0 ? -Math.PI / 2 : Math.PI / 2;
    scene.add(truck);
    const travel = x1 - x0 + 24;
    movers.push((seconds) => {
      const distance = (seconds * lane.speed + lane.offset * travel) % travel;
      const x = lane.direction > 0 ? x0 - 12 + distance : x1 + 12 - distance;
      truck.position.set(x, GROUND_Y, lane.z);
    });
  });

  // One truck pulling up to a free dock and backing in, on a loop.
  const target = shell.docks[shell.arrivalDock];
  if (target !== undefined) {
    const fleet = fleetAt(1);
    const truck = buildTruck(parts, disposer, { ...fleet, tractor: true, trailer: true });
    scene.add(truck);
    const cycle = 36;
    movers.push((seconds) => {
      const t = (seconds % cycle) / cycle;
      if (t < 0.35) {
        // Drive in on the road, heading +X.
        const p = t / 0.35;
        truck.rotation.y = -Math.PI / 2;
        truck.position.set(x0 + (target - 8 - x0) * easeOut(p), GROUND_Y, laneZ);
      } else if (t < 0.55) {
        // Swing the rear toward the door.
        const p = (t - 0.35) / 0.2;
        truck.rotation.y = -Math.PI / 2 + (Math.PI / 2) * easeInOut(p);
        truck.position.set(target - 8 + 8 * easeInOut(p), GROUND_Y, laneZ + 9 * easeInOut(p));
      } else if (t < 0.8) {
        // Back straight onto the dock bumpers.
        const p = (t - 0.55) / 0.25;
        truck.rotation.y = 0;
        const start = laneZ + 9;
        truck.position.set(target, GROUND_Y, start + (-0.75 - start) * easeOut(p));
      } else {
        truck.rotation.y = 0;
        truck.position.set(target, GROUND_Y, -0.75);
      }
    });
  }
}

function easeOut(value: number): number {
  return 1 - (1 - value) * (1 - value);
}

function easeInOut(value: number): number {
  return value < 0.5 ? 2 * value * value : 1 - (-2 * value + 2) ** 2 / 2;
}

function addForklift(scene: THREE.Scene, disposer: Disposer, layout: WarehouseLayout): Mover {
  const yellow = disposer.track(new THREE.MeshStandardMaterial({ color: 0xf2b200, roughness: 0.35, metalness: 0.3 }));
  const dark = disposer.track(new THREE.MeshStandardMaterial({ color: 0x1c1d1f, roughness: 0.6, metalness: 0.3 }));
  const steel = disposer.track(new THREE.MeshStandardMaterial({ color: 0x8e979f, roughness: 0.35, metalness: 0.8 }));
  const group = new THREE.Group();
  group.name = "forklift";
  const body = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(1.15, 0.75, 1.9)), yellow);
  body.position.set(0, 0.7, -0.15);
  const weight = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(1.15, 0.6, 0.45)), dark);
  weight.position.set(0, 0.85, -1.05);
  const seat = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(0.55, 0.45, 0.5)), dark);
  seat.position.set(0, 1.3, -0.45);
  const roof = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(1.15, 0.06, 1.25)), dark);
  roof.position.set(0, 2.15, -0.3);
  group.add(body, weight, seat, roof);
  for (const [x, z] of [
    [-0.52, 0.25],
    [0.52, 0.25],
    [-0.52, -0.85],
    [0.52, -0.85],
  ] as const) {
    const post = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(0.06, 1.1, 0.06)), dark);
    post.position.set(x, 1.6, z);
    group.add(post);
  }
  for (const x of [-0.32, 0.32]) {
    const rail = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(0.1, 2.3, 0.1)), steel);
    rail.position.set(x, 1.2, 0.85);
    const fork = new THREE.Mesh(disposer.track(new THREE.BoxGeometry(0.12, 0.05, 1.1)), steel);
    fork.position.set(x * 0.9, 0.18, 1.45);
    group.add(rail, fork);
  }
  const wheel = disposer.track(new THREE.CylinderGeometry(0.28, 0.28, 0.2, 16));
  for (const [x, z] of [
    [-0.55, 0.45],
    [0.55, 0.45],
    [-0.55, -0.75],
    [0.55, -0.75],
  ] as const) {
    const tire = new THREE.Mesh(wheel, dark);
    tire.rotation.z = Math.PI / 2;
    tire.position.set(x, 0.28, z);
    group.add(tire);
  }
  // Carried load.
  const pallet = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(1.0, PALLET_THICKNESS, 1.1)),
    disposer.track(new THREE.MeshStandardMaterial({ map: disposer.track(palletTexture()), roughness: 0.85 })),
  );
  pallet.position.set(0, 0.3, 1.5);
  const load = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(0.95, 0.6, 1.05)),
    disposer.track(new THREE.MeshStandardMaterial({ map: disposer.track(cartonTexture()), roughness: 0.85 })),
  );
  load.position.set(0, 0.67, 1.5);
  group.add(pallet, load);
  group.traverse((child) => {
    if ((child as THREE.Mesh).isMesh) child.castShadow = true;
  });
  scene.add(group);

  const from = 4;
  const to = Math.max(layout.building.width - 4, from + 8);
  const z = (FLOOR_MARKS.laneStart + FLOOR_MARKS.laneEnd) / 2;
  const leg = (to - from) / 2.2;
  return (seconds) => {
    const cycle = leg * 2 + 2;
    const t = seconds % cycle;
    if (t < leg) {
      group.position.set(from + ((to - from) * t) / leg, 0, z);
      group.rotation.y = Math.PI / 2;
    } else if (t < leg + 1) {
      group.position.set(to, 0, z);
      group.rotation.y = Math.PI / 2 + Math.PI * (t - leg);
    } else if (t < leg * 2 + 1) {
      group.position.set(to - ((to - from) * (t - leg - 1)) / leg, 0, z);
      group.rotation.y = -Math.PI / 2;
    } else {
      group.position.set(from, 0, z);
      group.rotation.y = -Math.PI / 2 + Math.PI * (t - leg * 2 - 1);
    }
  };
}

/* ------------------------------------------------------------------- racks */

type SteelMaterials = {
  upright: THREE.Material;
  beam: THREE.Material;
  safety: THREE.Material;
  wire: THREE.Material;
  lane: THREE.Material;
};

function addAisleFloor(
  group: THREE.Object3D,
  disposer: Disposer,
  material: THREE.Material,
  aisle: AisleLayout,
  slot: SlotSize,
): void {
  const bounds = aisleBounds(aisle, slot, 0.15);
  const thickness = 0.1;
  const width = bounds.x1 - bounds.x0;
  const depth = bounds.z1 - bounds.z0;
  const cx = (bounds.x0 + bounds.x1) / 2;
  const cz = (bounds.z0 + bounds.z1) / 2;
  const strips = [
    { x: cx, z: bounds.z0, sx: width, sz: thickness },
    { x: cx, z: bounds.z1, sx: width, sz: thickness },
    { x: bounds.x0, z: cz, sx: thickness, sz: depth },
    { x: bounds.x1, z: cz, sx: thickness, sz: depth },
  ];
  const geometry = disposer.track(new THREE.PlaneGeometry(1, 1));
  for (const strip of strips) {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.rotation.x = -Math.PI / 2;
    mesh.scale.set(strip.sx, strip.sz, 1);
    mesh.position.set(strip.x, 0.008, strip.z);
    group.add(mesh);
  }
}

function addRack(
  group: THREE.Object3D,
  disposer: Disposer,
  aisle: AisleLayout,
  slot: SlotSize,
  steel: SteelMaterials,
): void {
  const metrics = rackMetrics(aisle, slot);
  const dummy = new THREE.Object3D();
  const frames = aisle.columns + 1;
  const height = metrics.rackHeight;
  const beamLevels = metrics.beamCount;

  const posts = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(0.09, height, 0.075)),
    steel.upright,
    frames * 2,
  );
  const braceStep = 1.1;
  const bracesPerFrame = Math.ceil(height / braceStep) + 1;
  const braces = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(0.035, 1, 0.035)),
    steel.upright,
    frames * bracesPerFrame,
  );
  const beams = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(0.05, 0.12, metrics.bayInner)),
    steel.beam,
    aisle.columns * beamLevels * 2,
  );
  const decks = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(metrics.depth * 0.98, 0.02, metrics.bayInner * 0.99)),
    steel.wire,
    aisle.columns * beamLevels,
  );
  const guards = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(0.22, 0.4, 0.2)),
    steel.safety,
    frames + 2,
  );
  const feet = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(0.16, 0.02, 0.16)),
    steel.upright,
    frames * 2,
  );

  let postIndex = 0;
  let braceIndex = 0;
  for (let frame = 0; frame < frames; frame += 1) {
    const along = frame * metrics.pitch;
    for (const across of [0, metrics.depth]) {
      const point = worldPoint(aisle, along, across, height / 2);
      place(posts, postIndex, dummy, point.x, point.y, point.z, metrics.yaw);
      const foot = worldPoint(aisle, along, across, 0.01);
      place(feet, postIndex, dummy, foot.x, foot.y, foot.z, metrics.yaw);
      postIndex += 1;
    }
    // Zig-zag frame bracing between the front and back uprights.
    for (let step = 0; step < bracesPerFrame; step += 1) {
      const y0 = Math.min(step * braceStep + 0.15, height - 0.1);
      const y1 = Math.min((step + 1) * braceStep + 0.15, height - 0.1);
      if (y1 - y0 < 0.2) continue;
      const fromFront = step % 2 === 0;
      const a = toVector(worldPoint(aisle, along, fromFront ? 0.04 : metrics.depth - 0.04, y0));
      const b = toVector(worldPoint(aisle, along, fromFront ? metrics.depth - 0.04 : 0.04, y1));
      placeSegment(braces, braceIndex, dummy, a, b);
      braceIndex += 1;
    }
    const guard = worldPoint(aisle, along, -0.06, 0.2);
    place(guards, frame, dummy, guard.x, guard.y, guard.z, metrics.yaw);
  }
  braces.count = braceIndex;
  // End-of-aisle barriers at both ends of the run.
  const startGuard = worldPoint(aisle, -0.25, metrics.depth / 2, 0.2);
  const endGuard = worldPoint(aisle, metrics.length + 0.25, metrics.depth / 2, 0.2);
  place(guards, frames, dummy, startGuard.x, startGuard.y, startGuard.z, metrics.yaw + Math.PI / 2, 1, 1, metrics.depth / 0.2);
  place(guards, frames + 1, dummy, endGuard.x, endGuard.y, endGuard.z, metrics.yaw + Math.PI / 2, 1, 1, metrics.depth / 0.2);

  let beamIndex = 0;
  let deckIndex = 0;
  for (let column = 0; column < aisle.columns; column += 1) {
    const along = column * metrics.pitch + metrics.upright / 2 + metrics.bayInner / 2;
    for (let level = 0; level < beamLevels; level += 1) {
      const y = level * slot.height + 0.1;
      for (const across of [0, metrics.depth]) {
        const point = worldPoint(aisle, along, across, y);
        place(beams, beamIndex, dummy, point.x, point.y, point.z, metrics.yaw);
        beamIndex += 1;
      }
      const deck = worldPoint(aisle, along, metrics.depth / 2, deckTopY(level, slot.height) - 0.01);
      place(decks, deckIndex, dummy, deck.x, deck.y, deck.z, metrics.yaw);
      deckIndex += 1;
    }
  }

  for (const mesh of [posts, braces, beams, decks, guards, feet]) {
    mesh.castShadow = mesh !== feet;
    mesh.receiveShadow = true;
    commit(mesh);
    group.add(mesh);
  }

  // Bay numbers on top of the picking face.
  const bayGeometry = disposer.track(new THREE.PlaneGeometry(0.5, 0.3));
  for (let column = 1; column <= aisle.columns; column += 1) {
    const sign = new THREE.Mesh(
      bayGeometry,
      disposer.track(
        new THREE.MeshBasicMaterial({
          map: disposer.track(
            signTexture(String(column).padStart(2, "0"), { width: 128, height: 76, background: "#f7f5f0", color: "#1c1b19" }),
          ),
        }),
      ),
    );
    const along = (column - 1) * metrics.pitch + metrics.upright / 2 + metrics.bayInner / 2;
    const point = worldPoint(aisle, along, -0.04, height - 0.25);
    sign.position.set(point.x, point.y, point.z);
    sign.rotation.y = faceYaw(aisle);
    group.add(sign);
  }
}

/** Plane rotation that faces the picking lane (−across). */
function faceYaw(aisle: AisleLayout): number {
  return aisle.orientation === "z" ? -Math.PI / 2 : Math.PI;
}

/** Plane rotation that faces the staging side (−along). */
function endYaw(aisle: AisleLayout): number {
  return aisle.orientation === "z" ? Math.PI : -Math.PI / 2;
}

function addAisleSign(group: THREE.Object3D, disposer: Disposer, aisle: AisleLayout, slot: SlotSize): THREE.Mesh {
  const metrics = rackMetrics(aisle, slot);
  // Letter board on the end frame, as in most racked warehouses.
  const letter = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(1.0, 0.8)),
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(
          signTexture(aisle.id, {
            width: 256,
            height: 200,
            background: "#FDD402",
            color: "#0A0A0A",
            border: "#0A0A0A",
            font: `700 ${aisle.id.length > 2 ? 96 : 130}px sans-serif`,
          }),
        ),
        roughness: 0.5,
      }),
    ),
  );
  const at = worldPoint(aisle, -0.08, metrics.depth / 2, metrics.rackHeight - 1.1);
  letter.position.set(at.x, at.y, at.z);
  letter.rotation.y = endYaw(aisle);
  letter.userData.aisleId = aisle.id;
  group.add(letter);

  // Hanging lane sign over the aisle entrance; also the click target.
  const board = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(2.9, 0.76)),
    disposer.track(
      new THREE.MeshStandardMaterial({
        map: disposer.track(brandedSignTexture({ kicker: "PASILLO", text: aisle.id })),
        roughness: 0.5,
        side: THREE.DoubleSide,
      }),
    ),
  );
  const hang = worldPoint(aisle, -0.6, -2.2, metrics.rackHeight + 0.5);
  board.position.set(hang.x, hang.y, hang.z);
  board.rotation.y = endYaw(aisle);
  board.userData.aisleId = aisle.id;
  group.add(board);
  return board;
}

function addAislePick(
  group: THREE.Object3D,
  disposer: Disposer,
  material: THREE.Material,
  aisle: AisleLayout,
  slot: SlotSize,
): THREE.Mesh {
  const bounds = aisleBounds(aisle, slot, 0.4);
  const metrics = rackMetrics(aisle, slot);
  const mesh = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(bounds.x1 - bounds.x0, metrics.rackHeight, bounds.z1 - bounds.z0)),
    material,
  );
  mesh.position.set((bounds.x0 + bounds.x1) / 2, metrics.rackHeight / 2, (bounds.z0 + bounds.z1) / 2);
  mesh.userData.aisleId = aisle.id;
  group.add(mesh);
  return mesh;
}

/* ------------------------------------------------------------------- slots */

function slotHash(code: string): number {
  let hash = 2166136261;
  for (let index = 0; index < code.length; index += 1) {
    hash ^= code.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function cellHeight(slot: SlotSize): number {
  return slot.height - 0.2;
}

function addSlots(
  aisleGroups: ReadonlyMap<string, THREE.Group>,
  disposer: Disposer,
  layout: WarehouseLayout,
  slotInfo: ReadonlyMap<string, SlotInfo>,
  pickMaterial: THREE.Material,
  cartonMaterial: THREE.Material,
): { aisles: AisleSlots[]; pickMeshes: THREE.InstancedMesh[] } {
  const slot = layout.slot;
  const pallet = disposer.track(new THREE.BoxGeometry(1.2, PALLET_THICKNESS, 1.0));
  const palletMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ map: disposer.track(palletTexture()), roughness: 0.85 }),
  );
  const carton = disposer.track(new THREE.BoxGeometry(1.14, CARTON_LAYER_HEIGHT - 0.012, 0.98));
  const cell = disposer.track(new THREE.BoxGeometry(slot.depth * 0.96, cellHeight(slot), slot.width * 0.92));
  const highlightMaterial = disposer.track(
    new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.3, depthWrite: false }),
  );
  const edgeMaterial = disposer.track(
    new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95 }),
  );
  const dummy = new THREE.Object3D();
  const aisles: AisleSlots[] = [];
  const pickMeshes: THREE.InstancedMesh[] = [];

  for (const aisle of layout.aisles) {
    const parent = aisleGroups.get(aisle.id);
    if (!parent) continue;
    const metrics = rackMetrics(aisle, slot);
    const rows = enumerateAisle(aisle).map((row) => {
      const parts = levelParts(row.level, aisle.levels);
      const along = slotAlong(aisle, slot, row.column, row.level);
      const center = worldPoint(aisle, along, metrics.depth / 2, deckTopY(parts.beamIndex, slot.height) + cellHeight(slot) / 2);
      return {
        ...row,
        aisleId: aisle.id,
        info: slotInfo.get(row.code),
        cell: toVector(center),
        along,
        deck: deckTopY(parts.beamIndex, slot.height),
      };
    });
    const occupied = rows.filter((row) => row.info);
    const layerCount = (row: (typeof rows)[number]) => {
      const hash = slotHash(row.code);
      const qty = row.info?.quantity ?? 0;
      if (qty >= 200) return DEFAULT_TIHI_LAYERS;
      return Math.max(1, Math.min(DEFAULT_TIHI_LAYERS, 1 + (hash % DEFAULT_TIHI_LAYERS)));
    };
    const totalCartons = occupied.reduce((sum, row) => sum + layerCount(row), 0);
    const pallets = occupied.length > 0 ? new THREE.InstancedMesh(pallet, palletMaterial, occupied.length) : null;
    const cartons = totalCartons > 0 ? new THREE.InstancedMesh(carton, cartonMaterial, totalCartons) : null;
    const cartonOwners: AisleSlots["cartonOwners"] = [];
    const pickMesh = new THREE.InstancedMesh(cell, pickMaterial, Math.max(rows.length, 1));
    pickMesh.userData.items = rows.map(({ code, aisleId, column, level }) => ({ code, aisleId, column, level }));

    let palletIndex = 0;
    let cartonIndex = 0;
    rows.forEach((row, index) => {
      place(pickMesh, index, dummy, row.cell.x, row.cell.y, row.cell.z, metrics.yaw);
      if (!row.info) return;
      const hash = slotHash(row.code);
      const jitter = ((hash >>> 8) % 1000) / 1000;
      const base = worldPoint(aisle, row.along, metrics.depth / 2, row.deck + PALLET_THICKNESS / 2);
      if (pallets) place(pallets, palletIndex, dummy, base.x, base.y, base.z, metrics.yaw);
      palletIndex += 1;
      const layers = layerCount(row);
      for (let layer = 0; layer < layers; layer += 1) {
        const y = row.deck + PALLET_THICKNESS + CARTON_LAYER_HEIGHT / 2 + layer * CARTON_LAYER_HEIGHT;
        const shift = ((((hash >>> (layer * 3)) % 7) - 3) / 3) * 0.02;
        const at = worldPoint(aisle, row.along + shift, metrics.depth / 2 + shift * 0.6, y);
        // A partial top tier on some pallets.
        const partial = layer === layers - 1 && layers > 1 && hash % 4 === 0;
        const yaw = metrics.yaw + ((((hash >>> (layer * 5)) % 9) - 4) / 4) * 0.012;
        if (cartons) {
          if (partial) {
            const half = worldPoint(aisle, row.along - 0.24, metrics.depth / 2, y);
            place(cartons, cartonIndex, dummy, half.x, half.y, half.z, yaw, 1, 1, 0.5);
          } else {
            place(cartons, cartonIndex, dummy, at.x, at.y, at.z, yaw);
          }
        }
        cartonOwners.push({ code: row.code, jitter });
        cartonIndex += 1;
      }
    });

    const highlightFill = new THREE.InstancedMesh(cell, highlightMaterial.clone(), Math.max(rows.length, 1));
    disposer.track(highlightFill.material as THREE.Material);
    highlightFill.visible = false;
    highlightFill.renderOrder = 2;
    const highlightEdges = new THREE.LineSegments(new THREE.BufferGeometry(), edgeMaterial.clone());
    disposer.track(highlightEdges.material as THREE.Material);
    highlightEdges.visible = false;
    highlightEdges.renderOrder = 3;

    commit(pickMesh);
    parent.add(pickMesh, highlightFill, highlightEdges);
    pickMeshes.push(pickMesh);
    for (const mesh of [pallets, cartons]) {
      if (!mesh) continue;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      commit(mesh);
      parent.add(mesh);
    }
    aisles.push({
      aisle,
      rows: rows.map(({ code, aisleId, column, level, info, cell: center }) => ({
        code,
        aisleId,
        column,
        level,
        info,
        cell: center,
      })),
      highlightFill,
      highlightEdges,
      cartons,
      cartonOwners,
    });
  }
  return { aisles, pickMeshes };
}

function matchesFilter(info: SlotInfo | undefined, filter: HighlightFilter): boolean {
  if (filter === "empty") return !info;
  if (filter === "occupied") return Boolean(info);
  if (filter === "multi") return Boolean(info && info.skus > 1);
  return false;
}

function applyHighlight(entry: AisleSlots, filter: HighlightFilter, slot: SlotSize): void {
  const dummy = new THREE.Object3D();
  const metrics = rackMetrics(entry.aisle, slot);
  const fill = entry.highlightFill;
  const edges = entry.highlightEdges;
  edges.geometry.dispose();
  if (filter === "none") {
    fill.visible = false;
    edges.visible = false;
    edges.geometry = new THREE.BufferGeometry();
    return;
  }
  const color = HIGHLIGHT_COLORS[filter];
  (fill.material as THREE.MeshBasicMaterial).color.setHex(color);
  (edges.material as THREE.LineBasicMaterial).color.setHex(color);
  const halfX = (slot.depth * 0.96) / 2;
  const halfY = cellHeight(slot) / 2;
  const halfZ = (slot.width * 0.92) / 2;
  const corners: Array<[number, number, number]> = [];
  for (const x of [-halfX, halfX]) for (const y of [-halfY, halfY]) for (const z of [-halfZ, halfZ]) corners.push([x, y, z]);
  const pairs: Array<[number, number]> = [
    [0, 1], [2, 3], [4, 5], [6, 7],
    [0, 2], [1, 3], [4, 6], [5, 7],
    [0, 4], [1, 5], [2, 6], [3, 7],
  ];
  const positions: number[] = [];
  const cos = Math.cos(metrics.yaw);
  const sin = Math.sin(metrics.yaw);
  let shown = 0;
  entry.rows.forEach((row, index) => {
    const match = matchesFilter(row.info, filter);
    place(fill, index, dummy, row.cell.x, row.cell.y, row.cell.z, metrics.yaw, match ? 1 : 0, match ? 1 : 0, match ? 1 : 0);
    if (!match) return;
    shown += 1;
    for (const [a, b] of pairs) {
      for (const corner of [corners[a], corners[b]]) {
        if (!corner) continue;
        const [x, y, z] = corner;
        positions.push(row.cell.x + x * cos + z * sin, row.cell.y + y, row.cell.z - x * sin + z * cos);
      }
    }
  });
  commit(fill);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  edges.geometry = geometry;
  fill.visible = shown > 0;
  edges.visible = shown > 0;
}

/* --------------------------------------------------------------- selection */

function createSelectionMarker(disposer: Disposer, slot: SlotSize) {
  const group = new THREE.Group();
  group.name = "slot-selection";
  group.visible = false;
  const size = new THREE.Vector3(slot.depth * 1.02, cellHeight(slot) + 0.06, slot.width * 0.98);
  const box = disposer.track(new THREE.BoxGeometry(size.x, size.y, size.z));
  const fill = new THREE.Mesh(
    box,
    disposer.track(new THREE.MeshBasicMaterial({ color: 0xfdd402, transparent: true, opacity: 0.16, depthWrite: false })),
  );
  const edges = new THREE.LineSegments(
    disposer.track(new THREE.EdgesGeometry(box)),
    disposer.track(new THREE.LineBasicMaterial({ color: 0xfdd402 })),
  );
  const frame = new THREE.Group();
  frame.add(fill, edges);
  const stem = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(0.03, 1, 0.03)),
    disposer.track(new THREE.MeshBasicMaterial({ color: 0xfdd402 })),
  );
  const calloutMaterial = new THREE.SpriteMaterial({ transparent: true, depthTest: false });
  const callout = new THREE.Sprite(calloutMaterial);
  callout.renderOrder = 10;
  callout.scale.set(1.5, 0.47, 1);
  group.add(frame, stem, callout);
  let texture: THREE.Texture | null = null;

  return {
    group,
    show: (aisle: AisleLayout, cell: THREE.Vector3, code: string) => {
      const metrics = rackMetrics(aisle, slot);
      frame.position.copy(cell);
      frame.rotation.set(0, metrics.yaw, 0);
      const lift = Math.min(0.9, Math.max(0.55, metrics.rackHeight - cell.y));
      const face = worldPoint(aisle, 0, -0.35, 0);
      const offsetX = face.x - aisle.origin.x;
      const offsetZ = face.z - aisle.origin.z;
      const top = cell.y + size.y / 2;
      callout.position.set(cell.x + offsetX, top + lift, cell.z + offsetZ);
      stem.scale.y = lift;
      stem.position.set(cell.x + offsetX, top + lift / 2 - 0.12, cell.z + offsetZ);
      texture?.dispose();
      texture = calloutTexture(code);
      calloutMaterial.map = texture;
      calloutMaterial.needsUpdate = true;
      group.visible = true;
    },
    hide: () => {
      group.visible = false;
    },
    pulse: (seconds: number) => {
      if (!group.visible) return;
      (fill.material as THREE.MeshBasicMaterial).opacity = 0.12 + 0.1 * (0.5 + 0.5 * Math.sin(seconds * 4));
    },
    dispose: () => {
      texture?.dispose();
      calloutMaterial.dispose();
    },
  };
}

function addLocationLabels(group: THREE.Group, aisle: AisleLayout, slot: SlotSize): void {
  const metrics = rackMetrics(aisle, slot);
  const geometry = new THREE.PlaneGeometry(0.5, 0.12);
  group.userData.geometry = geometry;
  for (const row of enumerateAisle(aisle)) {
    const parts = levelParts(row.level, aisle.levels);
    const along = slotAlong(aisle, slot, row.column, row.level);
    const point = worldPoint(aisle, along, -0.035, parts.beamIndex * slot.height + 0.1);
    const material = new THREE.MeshBasicMaterial({
      map: signTexture(row.code, {
        width: 256,
        height: 60,
        background: "#ffffff",
        color: "#111111",
        font: "700 40px sans-serif",
      }),
    });
    const label = new THREE.Mesh(geometry, material);
    label.position.set(point.x, point.y, point.z);
    label.rotation.y = faceYaw(aisle);
    group.add(label);
  }
  void metrics;
}

function clearLabels(group: THREE.Group): void {
  for (const child of group.children) {
    const mesh = child as THREE.Mesh;
    const material = mesh.material as THREE.MeshBasicMaterial;
    material.map?.dispose();
    material.dispose();
  }
  (group.userData.geometry as THREE.BufferGeometry | undefined)?.dispose();
  group.userData.geometry = undefined;
  group.clear();
}

/* ----------------------------------------------------------------- helpers */

function toVector(point: Vec3): THREE.Vector3 {
  return new THREE.Vector3(point.x, point.y, point.z);
}

const UP = new THREE.Vector3(0, 1, 0);

/** Stretch a unit-tall instance between two points. */
function placeSegment(
  mesh: THREE.InstancedMesh,
  index: number,
  dummy: THREE.Object3D,
  a: THREE.Vector3,
  b: THREE.Vector3,
): void {
  const direction = new THREE.Vector3().subVectors(b, a);
  const length = direction.length();
  dummy.position.copy(a).add(b).multiplyScalar(0.5);
  dummy.quaternion.setFromUnitVectors(UP, direction.normalize());
  dummy.scale.set(1, length, 1);
  dummy.updateMatrix();
  mesh.setMatrixAt(index, dummy.matrix);
  dummy.quaternion.identity();
}

function place(
  mesh: THREE.InstancedMesh,
  index: number,
  dummy: THREE.Object3D,
  x: number,
  y: number,
  z: number,
  yaw: number,
  scaleX = 1,
  scaleY = 1,
  scaleZ = 1,
): void {
  dummy.position.set(x, y, z);
  dummy.rotation.set(0, yaw, 0);
  dummy.scale.set(scaleX, scaleY, scaleZ);
  dummy.updateMatrix();
  mesh.setMatrixAt(index, dummy.matrix);
}

function commit(mesh: THREE.InstancedMesh): void {
  mesh.instanceMatrix.needsUpdate = true;
  mesh.computeBoundingSphere();
  mesh.computeBoundingBox();
}

class Disposer {
  private readonly items: Array<{ dispose: () => void }> = [];

  track<T extends { dispose: () => void }>(item: T): T {
    this.items.push(item);
    return item;
  }

  dispose(): void {
    for (const item of this.items) item.dispose();
    this.items.length = 0;
  }
}

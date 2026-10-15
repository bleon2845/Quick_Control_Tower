import * as THREE from "three";
import { LOCATION_COLORS, enumerateAisle } from "./data";
import {
  RACK_STEEL,
  aisleBounds,
  aisleLabelPoint,
  rackMetrics,
  slotPosition,
  warehouseFocus,
  worldPoint,
} from "./layout";
import type { AisleLayout, SlotSize, WarehouseLayout } from "./types";

const BACKGROUND = 0xe4e2dc;
const FLOOR = 0xf7f5f0;
const LANE = 0xfdd402;
const STEEL = 0x2a2a2a;
const SHELF = 0xe36f1c;
const LANE_OFFSET = 1.45;

export type SlotSelection = {
  code: string;
  aisleId: string;
  column: number;
  level: string;
};

export type MapHit =
  | { kind: "slot"; slot: SlotSelection }
  | { kind: "aisle"; aisleId: string };

export type StorageScene = {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  target: THREE.Vector3;
  pick: (raycaster: THREE.Raycaster) => MapHit | null;
  selectAisle: (aisleId: string | null) => void;
  selectSlot: (code: string | null) => void;
  dispose: () => void;
};

export function createStorageScene(
  layout: WarehouseLayout,
  occupiedCodes: ReadonlySet<string> = new Set(),
): StorageScene {
  const disposer = new Disposer();
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(BACKGROUND);

  const ambient = new THREE.AmbientLight(0xffffff, 0.96);
  const sun = new THREE.DirectionalLight(0xffffff, 0.72);
  sun.position.set(-40, 80, 50);
  scene.add(ambient, sun);

  const floorMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ color: FLOOR, roughness: 0.96, metalness: 0 }),
  );
  const floor = new THREE.Mesh(
    disposer.track(new THREE.PlaneGeometry(layout.building.width, layout.building.depth)),
    floorMaterial,
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(layout.building.width / 2, 0, layout.building.depth / 2);
  scene.add(floor);

  const laneMaterial = disposer.track(new THREE.MeshBasicMaterial({ color: LANE }));
  const steel = disposer.track(
    new THREE.MeshStandardMaterial({ color: STEEL, roughness: 0.42, metalness: 0.38 }),
  );
  const shelf = disposer.track(
    new THREE.MeshStandardMaterial({ color: SHELF, roughness: 0.58, metalness: 0.06 }),
  );
  const pickMaterial = disposer.track(
    new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }),
  );
  const pickables: THREE.Object3D[] = [];
  const selection = new THREE.LineSegments(
    disposer.track(new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 1, 1))),
    disposer.track(new THREE.LineBasicMaterial({ color: LANE })),
  );
  selection.visible = false;
  selection.name = "aisle-selection";
  scene.add(selection);

  for (const aisle of layout.aisles) {
    addAisleMarks(scene, disposer, laneMaterial, aisle, layout.slot);
    const label = addAisleLabel(scene, disposer, aisle, layout.slot);
    if (label) pickables.push(label);
    addRack(scene, disposer, aisle, layout.slot, steel, shelf);
    pickables.push(addAislePick(scene, disposer, pickMaterial, aisle, layout.slot));
  }

  addRackNumbers(scene, disposer, layout);
  const slots = addSlots(scene, disposer, layout, occupiedCodes);
  const levelGroup = new THREE.Group();
  levelGroup.name = "level-labels";
  scene.add(levelGroup);
  const levelTextures = new Map<string, THREE.Texture>();

  const focus = warehouseFocus(layout);
  const span = Math.max(layout.building.width, layout.building.depth, 40);
  const camera = new THREE.PerspectiveCamera(40, 1, 0.2, Math.max(800, span * 8));
  camera.position.set(focus.camera.x, focus.camera.y, focus.camera.z);

  const aislesById = new Map(layout.aisles.map((aisle) => [aisle.id, aisle]));

  return {
    scene,
    camera,
    target: new THREE.Vector3(focus.target.x, focus.target.y, focus.target.z),
    pick: (raycaster) => {
      const slotHit = raycaster.intersectObject(slots.mesh, false)[0];
      if (slotHit && slotHit.instanceId !== undefined) {
        const slot = slots.items[slotHit.instanceId];
        if (slot) return { kind: "slot", slot };
      }
      const aisleHit = raycaster.intersectObjects(pickables, false)[0];
      const aisleId = aisleHit?.object.userData.aisleId;
      return typeof aisleId === "string" ? { kind: "aisle", aisleId } : null;
    },
    selectAisle: (aisleId) => {
      clearGroup(levelGroup);
      const aisle = aisleId ? aislesById.get(aisleId) : undefined;
      if (!aisle) {
        selection.visible = false;
        return;
      }
      const bounds = aisleBounds(aisle, layout.slot, 0.2);
      const metrics = rackMetrics(aisle, layout.slot);
      selection.scale.set(bounds.x1 - bounds.x0, metrics.rackHeight, bounds.z1 - bounds.z0);
      selection.position.set(
        (bounds.x0 + bounds.x1) / 2,
        metrics.rackHeight / 2,
        (bounds.z0 + bounds.z1) / 2,
      );
      selection.visible = true;
      addLevelLabels(levelGroup, disposer, levelTextures, aisle, layout.slot);
    },
    selectSlot: (code) => {
      const point = code ? slots.positions.get(code) : undefined;
      if (!point) {
        slots.marker.visible = false;
        return;
      }
      slots.marker.position.copy(point);
      slots.marker.visible = true;
    },
    dispose: () => {
      clearGroup(levelGroup);
      scene.clear();
      disposer.dispose();
    },
  };
}

function addAisleMarks(
  scene: THREE.Scene,
  disposer: Disposer,
  material: THREE.Material,
  aisle: AisleLayout,
  slot: SlotSize,
): void {
  const bounds = aisleBounds(aisle, slot, 0.18);
  const metrics = rackMetrics(aisle, slot);
  addRect(scene, disposer, material, bounds);

  const height = 0.025;
  const y = 0.02;
  if (aisle.orientation === "z") {
    const geometry = disposer.track(new THREE.BoxGeometry(0.08, height, metrics.length));
    const line = new THREE.Mesh(geometry, material);
    line.position.set(aisle.origin.x - LANE_OFFSET, y, aisle.origin.z + metrics.length / 2);
    scene.add(line);
    return;
  }
  const geometry = disposer.track(new THREE.BoxGeometry(metrics.length, height, 0.08));
  const line = new THREE.Mesh(geometry, material);
  line.position.set(aisle.origin.x + metrics.length / 2, y, aisle.origin.z - LANE_OFFSET);
  scene.add(line);
}

function addRect(
  scene: THREE.Scene,
  disposer: Disposer,
  material: THREE.Material,
  bounds: { x0: number; x1: number; z0: number; z1: number },
): void {
  const thickness = 0.07;
  const height = 0.025;
  const y = 0.02;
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
  for (const strip of strips) {
    const geometry = disposer.track(new THREE.BoxGeometry(strip.sx, height, strip.sz));
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(strip.x, y, strip.z);
    scene.add(mesh);
  }
}

function addAislePick(
  scene: THREE.Scene,
  disposer: Disposer,
  material: THREE.Material,
  aisle: AisleLayout,
  slot: SlotSize,
): THREE.Mesh {
  const bounds = aisleBounds(aisle, slot, 0.4);
  const metrics = rackMetrics(aisle, slot);
  const mesh = new THREE.Mesh(
    disposer.track(
      new THREE.BoxGeometry(bounds.x1 - bounds.x0, metrics.rackHeight, bounds.z1 - bounds.z0),
    ),
    material,
  );
  mesh.position.set((bounds.x0 + bounds.x1) / 2, metrics.rackHeight / 2, (bounds.z0 + bounds.z1) / 2);
  mesh.userData.aisleId = aisle.id;
  scene.add(mesh);
  return mesh;
}

function addAisleLabel(
  scene: THREE.Scene,
  disposer: Disposer,
  aisle: AisleLayout,
  slot: SlotSize,
): THREE.Mesh | null {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const context = canvas.getContext("2d");
  if (!context) return null;
  const fontFamily = getComputedStyle(document.body).fontFamily || "sans-serif";
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = "#1c1b19";
  context.font = `700 168px ${fontFamily}`;
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(aisle.id, canvas.width / 2, canvas.height / 2);

  const texture = disposer.track(new THREE.CanvasTexture(canvas));
  texture.colorSpace = THREE.SRGBColorSpace;
  const material = disposer.track(
    new THREE.MeshBasicMaterial({ map: texture, transparent: true, depthWrite: false }),
  );
  const label = new THREE.Mesh(disposer.track(new THREE.PlaneGeometry(2.2, 1.1)), material);
  const point = aisleLabelPoint(aisle, slot);
  label.position.set(point.x, point.y, point.z);
  label.rotation.order = "YXZ";
  label.rotation.y = aisle.orientation === "x" ? Math.PI / 2 : 0;
  label.rotation.x = -Math.PI / 2;
  label.userData.aisleId = aisle.id;
  scene.add(label);
  return label;
}

function addRack(
  scene: THREE.Scene,
  disposer: Disposer,
  aisle: AisleLayout,
  slot: SlotSize,
  steel: THREE.Material,
  shelfMaterial: THREE.Material,
): void {
  const metrics = rackMetrics(aisle, slot);
  const dummy = new THREE.Object3D();
  const postCount = (aisle.columns + 1) * 2;
  const beamRows = metrics.beamCount + 1;
  const longBeamCount = aisle.columns * beamRows * 2;
  const crossBeamCount = (aisle.columns + 1) * beamRows;
  const shelfCount = aisle.columns * metrics.beamCount;

  const posts = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(metrics.upright, metrics.rackHeight, metrics.upright)),
    steel,
    postCount,
  );
  const longBeams = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(0.065, RACK_STEEL.beamHeight, metrics.bayInner)),
    steel,
    longBeamCount,
  );
  const crossBeams = new THREE.InstancedMesh(
    disposer.track(new THREE.BoxGeometry(metrics.depth, 0.05, 0.05)),
    steel,
    crossBeamCount,
  );
  const shelves = new THREE.InstancedMesh(
    disposer.track(
      new THREE.BoxGeometry(metrics.depth * 0.92, RACK_STEEL.shelfThickness, metrics.bayInner * 0.97),
    ),
    shelfMaterial,
    shelfCount,
  );

  let postIndex = 0;
  for (let column = 0; column <= aisle.columns; column += 1) {
    for (const across of [0, metrics.depth]) {
      const point = worldPoint(aisle, column * metrics.pitch, across, metrics.rackHeight / 2);
      place(posts, postIndex, dummy, point.x, point.y, point.z, 0);
      postIndex += 1;
    }
  }

  let longIndex = 0;
  let crossIndex = 0;
  let shelfIndex = 0;
  for (let column = 0; column < aisle.columns; column += 1) {
    const along = column * metrics.pitch + metrics.upright / 2 + metrics.bayInner / 2;
    for (let beam = 0; beam < beamRows; beam += 1) {
      const y =
        beam === metrics.beamCount
          ? metrics.rackHeight - RACK_STEEL.beamHeight / 2
          : beam * slot.height + RACK_STEEL.beamHeight / 2;
      for (const across of [0, metrics.depth]) {
        const point = worldPoint(aisle, along, across, y);
        place(longBeams, longIndex, dummy, point.x, point.y, point.z, metrics.yaw);
        longIndex += 1;
      }
    }
    for (let beam = 0; beam < metrics.beamCount; beam += 1) {
      const point = worldPoint(
        aisle,
        along,
        metrics.depth / 2,
        beam * slot.height + RACK_STEEL.beamHeight + RACK_STEEL.shelfThickness / 2,
      );
      place(shelves, shelfIndex, dummy, point.x, point.y, point.z, metrics.yaw);
      shelfIndex += 1;
    }
  }

  for (let column = 0; column <= aisle.columns; column += 1) {
    for (let beam = 0; beam < beamRows; beam += 1) {
      const y =
        beam === metrics.beamCount
          ? metrics.rackHeight - RACK_STEEL.beamHeight / 2
          : beam * slot.height + RACK_STEEL.beamHeight / 2;
      const point = worldPoint(aisle, column * metrics.pitch, metrics.depth / 2, y);
      place(crossBeams, crossIndex, dummy, point.x, point.y, point.z, metrics.yaw);
      crossIndex += 1;
    }
  }

  for (const mesh of [posts, longBeams, crossBeams, shelves]) {
    commit(mesh);
    scene.add(mesh);
  }
}

type SlotIndex = {
  mesh: THREE.InstancedMesh;
  items: SlotSelection[];
  positions: Map<string, THREE.Vector3>;
  marker: THREE.Mesh;
};

function addRackNumbers(scene: THREE.Scene, disposer: Disposer, layout: WarehouseLayout): void {
  const groups = new Map<string, Array<{ aisle: AisleLayout; column: number }>>();
  for (const aisle of layout.aisles) {
    for (let column = 1; column <= aisle.columns; column += 1) {
      const label = String(column).padStart(2, "0");
      const places = groups.get(label) ?? [];
      places.push({ aisle, column });
      groups.set(label, places);
    }
  }

  const geometry = disposer.track(new THREE.PlaneGeometry(0.9, 0.42));
  for (const [label, places] of groups) {
    const material = disposer.track(
      new THREE.MeshBasicMaterial({
        map: textTexture(disposer, label, "#1c1b19", "#fdd402"),
        transparent: true,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -2,
      }),
    );
    const mesh = new THREE.InstancedMesh(geometry, material, places.length);
    const dummy = new THREE.Object3D();
    places.forEach((placeAt, index) => {
      const metrics = rackMetrics(placeAt.aisle, layout.slot);
      const along =
        (placeAt.column - 1) * metrics.pitch + metrics.upright / 2 + metrics.bayInner / 2;
      const point = worldPoint(placeAt.aisle, along, -LANE_OFFSET, 0.05);
      dummy.position.set(point.x, point.y, point.z);
      dummy.rotation.order = "YXZ";
      dummy.rotation.y = metrics.yaw;
      dummy.rotation.x = -Math.PI / 2;
      dummy.rotation.z = 0;
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      mesh.setMatrixAt(index, dummy.matrix);
    });
    commit(mesh);
    scene.add(mesh);
  }
}

function addSlots(
  scene: THREE.Scene,
  disposer: Disposer,
  layout: WarehouseLayout,
  occupiedCodes: ReadonlySet<string>,
): SlotIndex {
  const items: SlotSelection[] = [];
  const positions = new Map<string, THREE.Vector3>();
  for (const aisle of layout.aisles) {
    for (const row of enumerateAisle(aisle)) {
      items.push({ ...row, aisleId: aisle.id });
      positions.set(row.code, new THREE.Vector3());
    }
  }

  const slot = layout.slot;
  const boxHeight = slot.height * 0.52;
  const geometry = disposer.track(new THREE.BoxGeometry(slot.depth * 0.72, boxHeight, slot.width * 0.78));
  const pickMaterial = disposer.track(
    new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }),
  );
  const pickMesh = new THREE.InstancedMesh(geometry, pickMaterial, Math.max(items.length, 1));
  const boxMaterial = disposer.track(
    new THREE.MeshStandardMaterial({ color: LOCATION_COLORS.occupied, roughness: 0.68, metalness: 0.04 }),
  );
  const occupied = items.filter((item) => occupiedCodes.has(item.code));
  const boxMesh =
    occupied.length > 0
      ? new THREE.InstancedMesh(geometry, boxMaterial, occupied.length)
      : null;
  const dummy = new THREE.Object3D();
  let boxIndex = 0;

  items.forEach((item, index) => {
    const aisle = layout.aisles.find((candidate) => candidate.id === item.aisleId);
    if (!aisle) return;
    const metrics = rackMetrics(aisle, slot);
    const point = slotPosition(aisle, slot, item.column, item.level);
    positions.get(item.code)?.set(point.x, point.y, point.z);
    place(pickMesh, index, dummy, point.x, point.y, point.z, metrics.yaw);
    if (boxMesh && occupiedCodes.has(item.code)) {
      place(boxMesh, boxIndex, dummy, point.x, point.y, point.z, metrics.yaw);
      boxIndex += 1;
    }
  });
  commit(pickMesh);
  scene.add(pickMesh);
  if (boxMesh) {
    commit(boxMesh);
    scene.add(boxMesh);
  }

  const marker = new THREE.Mesh(
    disposer.track(new THREE.BoxGeometry(slot.depth * 0.8, boxHeight + 0.08, slot.width * 0.86)),
    disposer.track(new THREE.MeshBasicMaterial({ color: LANE, wireframe: true })),
  );
  marker.visible = false;
  marker.name = "slot-selection";
  scene.add(marker);

  return { mesh: pickMesh, items, positions, marker };
}

function addLevelLabels(
  group: THREE.Group,
  disposer: Disposer,
  textures: Map<string, THREE.Texture>,
  aisle: AisleLayout,
  slot: SlotSize,
): void {
  const metrics = rackMetrics(aisle, slot);
  for (let column = 1; column <= aisle.columns; column += 1) {
    const along = (column - 1) * metrics.pitch + metrics.upright / 2 + metrics.bayInner / 2;
    metrics.beams.forEach((beam, beamIndex) => {
      const texture = textures.get(beam) ?? textTexture(disposer, beam, "#1c1b19", "#f7f5f0");
      textures.set(beam, texture);
      const sprite = new THREE.Sprite(
        new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false }),
      );
      const point = worldPoint(aisle, along, -0.12, beamIndex * slot.height + slot.height * 0.55);
      sprite.position.set(point.x, point.y, point.z);
      sprite.scale.set(0.42, 0.42, 1);
      group.add(sprite);
    });
  }
}

function textTexture(
  disposer: Disposer,
  label: string,
  color: string,
  background: string,
): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 128;
  const context = canvas.getContext("2d");
  if (!context) {
    const texture = new THREE.CanvasTexture(canvas);
    return disposer.track(texture);
  }
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = background;
  context.fillRect(8, 28, 112, 72);
  context.fillStyle = color;
  context.font = "700 64px sans-serif";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(label, canvas.width / 2, canvas.height / 2);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return disposer.track(texture);
}

function clearGroup(group: THREE.Group): void {
  for (const child of group.children) {
    const sprite = child as THREE.Sprite;
    sprite.material.dispose();
  }
  group.clear();
}

function place(
  mesh: THREE.InstancedMesh,
  index: number,
  dummy: THREE.Object3D,
  x: number,
  y: number,
  z: number,
  yaw: number,
): void {
  dummy.position.set(x, y, z);
  dummy.rotation.set(0, yaw, 0);
  dummy.scale.set(1, 1, 1);
  dummy.updateMatrix();
  mesh.setMatrixAt(index, dummy.matrix);
}

function commit(mesh: THREE.InstancedMesh): void {
  mesh.instanceMatrix.needsUpdate = true;
  mesh.computeBoundingSphere();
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

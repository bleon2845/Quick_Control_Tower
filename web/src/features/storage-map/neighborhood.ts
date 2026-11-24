import * as THREE from "three";
import raw from "./neighborhood.json";
import { GROUND_Y, type BuildingShell } from "./layout";
import { brandedSignTexture, canvasTexture, seeded, wallPanelTexture } from "./textures";

/**
 * Real surroundings of 8404 NW 90th St, Medley FL, from OpenStreetMap (ODbL).
 * neighborhood.json is in meters, in a frame centered on the host building:
 * X runs along its long side, -Z is its dock face. The scene puts our modeled
 * suite inside that building, dock wall on dock wall.
 */

type Point = [number, number];

type NeighborhoodData = {
  attribution: string;
  address: string;
  placement: { dockSide: string; suiteOffset: number };
  host: { length: number; width: number; footprint: Point[]; label: string };
  buildings: Array<{ p: Point[]; h: number }>;
  roads: Array<{ p: Point[]; w: number; k: string; n: string }>;
  rails: Array<{ p: Point[] }>;
  water: Point[][];
  waterways: Array<{ p: Point[]; w: number }>;
  green: Point[][];
  parking: Point[][];
  landuse: Point[][];
};

export const NEIGHBORHOOD = raw as unknown as NeighborhoodData;
export const NEIGHBORHOOD_ATTRIBUTION = NEIGHBORHOOD.attribution;

type Track = <T extends { dispose: () => void }>(item: T) => T;

export type NeighborhoodBuild = {
  /** Scene X range of the real host building. */
  host: { x0: number; x1: number };
  /** Depth of the paved court in front of our docks, up to the next building. */
  courtDepth: number;
  /** Polylines (scene XZ) of the larger streets, for animated traffic. */
  routes: THREE.Vector2[][];
  /** Address flag over the real building; the scene keeps it a fixed size on screen. */
  label: THREE.Sprite | null;
  /** Scene-space center and radius of everything drawn. */
  center: THREE.Vector3;
  radius: number;
};

const ROAD_Y = GROUND_Y + 0.03;
const MAJOR = new Set(["primary", "secondary", "tertiary", "trunk", "unclassified"]);

/** Frame → scene. Our dock wall (scene z = 0) sits on the host's dock face. */
function makeProjector(shell: BuildingShell) {
  const offset = NEIGHBORHOOD.placement.suiteOffset ?? 0;
  const halfWidth = NEIGHBORHOOD.host.width / 2;
  return (point: Point): THREE.Vector2 =>
    new THREE.Vector2(point[0] + shell.width / 2 - offset, point[1] + halfWidth);
}

export function addNeighborhood(scene: THREE.Scene, track: Track, shell: BuildingShell): NeighborhoodBuild {
  const project = makeProjector(shell);
  const group = new THREE.Group();
  group.name = "neighborhood";
  scene.add(group);

  // Base ground: Medley's industrial lots are mostly gravel and pavement.
  const extent = 1500;
  const ground = new THREE.Mesh(
    track(new THREE.PlaneGeometry(extent, extent)),
    track(
      new THREE.MeshStandardMaterial({
        map: track(groundTexture(extent / 12)),
        roughness: 0.95,
      }),
    ),
  );
  ground.rotation.x = -Math.PI / 2;
  const origin = project([0, 0]);
  ground.position.set(origin.x, GROUND_Y - 0.04, origin.y);
  ground.receiveShadow = true;
  group.add(ground);

  addAreas(group, track, NEIGHBORHOOD.green.map((ring) => ring.map(project)), 0x5d7a45, 0.0);
  addAreas(group, track, NEIGHBORHOOD.landuse.map((ring) => ring.map(project)), 0x9a9890, -0.01);
  addAreas(group, track, NEIGHBORHOOD.parking.map((ring) => ring.map(project)), 0x55585c, 0.01);
  addWater(group, track, NEIGHBORHOOD.water.map((ring) => ring.map(project)));

  const roads = NEIGHBORHOOD.roads.map((road) => ({ ...road, points: road.p.map(project) }));
  group.add(
    ribbonMesh(
      track,
      roads.map((road) => ({ points: road.points, width: road.w })),
      ROAD_Y,
      new THREE.MeshStandardMaterial({ color: 0xa4aab0, roughness: 0.9 }),
    ),
  );
  group.add(
    dashMesh(
      track,
      roads.filter((road) => road.w >= 8).map((road) => road.points),
      ROAD_Y + 0.02,
    ),
  );
  for (const waterway of NEIGHBORHOOD.waterways) {
    group.add(
      ribbonMesh(
        track,
        [{ points: waterway.p.map(project), width: waterway.w }],
        GROUND_Y + 0.01,
        new THREE.MeshStandardMaterial({ color: 0x3f7fa6, roughness: 0.2, metalness: 0.1 }),
      ),
    );
  }
  addRails(group, track, NEIGHBORHOOD.rails.map((rail) => rail.p.map(project)));
  addBuildings(group, track, NEIGHBORHOOD.buildings.map((item) => ({ ring: item.p.map(project), height: item.h })));
  const label = addHost(group, track, NEIGHBORHOOD.host.footprint.map(project), shell);
  addStreetNames(group, track, roads);

  const routes = roads
    .filter((road) => MAJOR.has(road.k) && polylineLength(road.points) > 220)
    .sort((a, b) => polylineLength(b.points) - polylineLength(a.points))
    .slice(0, 5)
    .map((road) => road.points);

  const hostRing = NEIGHBORHOOD.host.footprint.map(project);
  const xs = hostRing.map((point) => point.x);
  return {
    host: { x0: Math.min(...xs), x1: Math.max(...xs) },
    label,
    courtDepth: courtDepth(hostRing, NEIGHBORHOOD.buildings.map((item) => item.p.map(project))),
    routes,
    center: new THREE.Vector3(origin.x, 0, origin.y),
    radius: 650,
  };
}

/** Distance from our dock face (z = 0) to the nearest building across the court. */
function courtDepth(host: readonly THREE.Vector2[], others: readonly THREE.Vector2[][]): number {
  const xs = host.map((point) => point.x);
  const x0 = Math.min(...xs);
  const x1 = Math.max(...xs);
  let best = 40;
  for (const ring of others) {
    for (const point of ring) {
      if (point.x < x0 || point.x > x1 || point.y >= -2) continue;
      best = Math.min(best, -point.y);
    }
  }
  return Math.max(18, best - 1);
}

/* ----------------------------------------------------------------- pieces */

function groundTexture(repeat: number): THREE.CanvasTexture {
  return canvasTexture(
    256,
    256,
    (context, width, height) => {
      context.fillStyle = "#dde3d6";
      context.fillRect(0, 0, width, height);
      const random = seeded(211);
      for (let index = 0; index < 5000; index += 1) {
        const tone = random();
        context.fillStyle = tone > 0.6 ? "#e8ece2" : tone > 0.3 ? "#cfd6c7" : "#c5d0b8";
        context.globalAlpha = 0.15 + random() * 0.2;
        const size = 1 + random() * 3;
        context.fillRect(random() * width, random() * height, size, size);
      }
      context.globalAlpha = 1;
    },
    { repeat: [repeat, repeat] },
  );
}

function shapeFrom(ring: readonly THREE.Vector2[]): THREE.Shape {
  // Shapes live in XY; rotating them -90° about X maps shape Y onto scene -Z.
  return new THREE.Shape(ring.map((point) => new THREE.Vector2(point.x, -point.y)));
}

function addAreas(
  group: THREE.Group,
  track: Track,
  rings: readonly THREE.Vector2[][],
  color: number,
  lift: number,
): void {
  if (rings.length === 0) return;
  const material = track(new THREE.MeshStandardMaterial({ color, roughness: 0.95 }));
  for (const ring of rings) {
    if (ring.length < 3) continue;
    const mesh = new THREE.Mesh(track(new THREE.ShapeGeometry(shapeFrom(ring))), material);
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.y = GROUND_Y + 0.005 + lift;
    mesh.receiveShadow = true;
    group.add(mesh);
  }
}

function addWater(group: THREE.Group, track: Track, rings: readonly THREE.Vector2[][]): void {
  const material = track(
    new THREE.MeshStandardMaterial({ color: 0x2f6f95, roughness: 0.08, metalness: 0.2, envMapIntensity: 1.2 }),
  );
  for (const ring of rings) {
    if (ring.length < 3) continue;
    const water = new THREE.Mesh(track(new THREE.ShapeGeometry(shapeFrom(ring))), material);
    water.rotation.x = -Math.PI / 2;
    water.position.y = GROUND_Y + 0.02;
    group.add(water);
  }
}

function addBuildings(
  group: THREE.Group,
  track: Track,
  items: ReadonlyArray<{ ring: THREE.Vector2[]; height: number }>,
): void {
  const roof = track(new THREE.MeshStandardMaterial({ color: 0xd4d8dc, roughness: 0.8, metalness: 0.1 }));
  const wall = track(
    new THREE.MeshStandardMaterial({
      map: track(wallPanelTexture(0.25, 0.12)),
      color: 0xc9ced3,
      roughness: 0.7,
      metalness: 0.08,
    }),
  );
  for (const item of items) {
    if (item.ring.length < 3) continue;
    const geometry = track(
      new THREE.ExtrudeGeometry(shapeFrom(item.ring), { depth: item.height, bevelEnabled: false }),
    );
    const mesh = new THREE.Mesh(geometry, [roof, wall]);
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.y = GROUND_Y;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    group.add(mesh);
  }
}

/** The rest of the real building around our suite, drawn as a glass shell. */
function addHost(group: THREE.Group, track: Track, ring: THREE.Vector2[], shell: BuildingShell): THREE.Sprite | null {
  if (ring.length < 3) return null;
  const height = shell.roofY + 0.7 - GROUND_Y;
  const geometry = track(new THREE.ExtrudeGeometry(shapeFrom(ring), { depth: height, bevelEnabled: false }));
  const glass = new THREE.Mesh(
    geometry,
    track(
      new THREE.MeshStandardMaterial({
        color: 0xdfe6ec,
        transparent: true,
        opacity: 0.16,
        depthWrite: false,
        roughness: 0.2,
        metalness: 0.1,
      }),
    ),
  );
  glass.rotation.x = -Math.PI / 2;
  glass.position.y = GROUND_Y;
  glass.renderOrder = 1;
  const edges = new THREE.LineSegments(
    track(new THREE.EdgesGeometry(geometry, 20)),
    track(new THREE.LineBasicMaterial({ color: 0xfdd402, transparent: true, opacity: 0.85 })),
  );
  edges.rotation.x = -Math.PI / 2;
  edges.position.y = GROUND_Y;
  group.add(glass, edges);

  // Address flag over the roof, readable from the neighborhood view.
  let cx = 0;
  let cz = 0;
  for (const point of ring) {
    cx += point.x;
    cz += point.y;
  }
  cx /= ring.length;
  cz /= ring.length;
  const label = new THREE.Sprite(
    track(
      new THREE.SpriteMaterial({
        map: track(brandedSignTexture({ kicker: "QUICK · MEDLEY, FL", text: NEIGHBORHOOD.host.label, width: 1400, height: 220 })),
        depthTest: false,
        transparent: true,
      }),
    ),
  );
  label.scale.set(64, 10, 1);
  label.position.set(cx, shell.roofY + 18, cz);
  label.renderOrder = 20;
  group.add(label);
  return label;
}

function addRails(group: THREE.Group, track: Track, lines: readonly THREE.Vector2[][]): void {
  if (lines.length === 0) return;
  group.add(
    ribbonMesh(
      track,
      lines.map((points) => ({ points, width: 3.2 })),
      GROUND_Y + 0.025,
      new THREE.MeshStandardMaterial({ color: 0x5f574f, roughness: 1 }),
    ),
  );
  const steel = new THREE.MeshStandardMaterial({ color: 0xb0b6bc, roughness: 0.3, metalness: 0.9 });
  for (const side of [-0.72, 0.72]) {
    group.add(
      ribbonMesh(
        track,
        lines.map((points) => ({ points: offsetLine(points, side), width: 0.14 })),
        GROUND_Y + 0.12,
        side < 0 ? steel : steel.clone(),
      ),
    );
  }
}

function addStreetNames(
  group: THREE.Group,
  track: Track,
  roads: ReadonlyArray<{ points: THREE.Vector2[]; n: string; w: number }>,
): void {
  const placed: Array<{ name: string; at: THREE.Vector2 }> = [];
  const named = roads
    .filter((road) => road.n && polylineLength(road.points) > 120)
    .sort((a, b) => polylineLength(b.points) - polylineLength(a.points));
  for (const road of named) {
    const name = road.n.replace("Northwest", "NW");
    const { point, angle } = midpoint(road.points);
    if (placed.some((item) => item.name === name && item.at.distanceTo(point) < 260)) continue;
    placed.push({ name, at: point });
    const width = Math.max(18, name.length * 2.1);
    const texture = track(
      canvasTexture(1024, 96, (context, w, h) => {
        context.clearRect(0, 0, w, h);
        context.fillStyle = "rgba(255,255,255,0.92)";
        context.font = "700 64px sans-serif";
        context.textAlign = "center";
        context.textBaseline = "middle";
        context.fillText(name.toUpperCase(), w / 2, h / 2 + 3);
      }),
    );
    const plane = new THREE.Mesh(
      track(new THREE.PlaneGeometry(width, (width * 96) / 1024)),
      track(new THREE.MeshBasicMaterial({ map: texture, transparent: true, depthWrite: false })),
    );
    // Lay flat, reading along the street; flip so text is never upside down.
    let yaw = -angle;
    if (Math.cos(angle) < 0) yaw += Math.PI;
    plane.rotation.set(-Math.PI / 2, yaw, 0, "YXZ");
    plane.position.set(point.x, ROAD_Y + 0.06, point.y);
    plane.renderOrder = 2;
    group.add(plane);
  }
}

/* ------------------------------------------------------------- geometry */

/** One merged mesh of flat strips (roads, rails) with round joints. */
function ribbonMesh(
  track: Track,
  lines: ReadonlyArray<{ points: readonly THREE.Vector2[]; width: number }>,
  y: number,
  material: THREE.Material,
): THREE.Mesh {
  const positions: number[] = [];
  const push = (a: THREE.Vector2, b: THREE.Vector2, c: THREE.Vector2) => {
    positions.push(a.x, y, a.y, b.x, y, b.y, c.x, y, c.y);
  };
  for (const line of lines) {
    const half = line.width / 2;
    for (let index = 0; index < line.points.length - 1; index += 1) {
      const a = line.points[index];
      const b = line.points[index + 1];
      if (!a || !b) continue;
      const dir = new THREE.Vector2().subVectors(b, a);
      if (dir.lengthSq() < 1e-6) continue;
      dir.normalize();
      const normal = new THREE.Vector2(-dir.y, dir.x).multiplyScalar(half);
      const a1 = a.clone().add(normal);
      const a2 = a.clone().sub(normal);
      const b1 = b.clone().add(normal);
      const b2 = b.clone().sub(normal);
      push(a1, b1, a2);
      push(a2, b1, b2);
    }
    // Round joints so bends and junctions have no gaps.
    const segments = 10;
    for (const point of line.points) {
      for (let step = 0; step < segments; step += 1) {
        const t0 = (step / segments) * Math.PI * 2;
        const t1 = ((step + 1) / segments) * Math.PI * 2;
        push(
          point,
          new THREE.Vector2(point.x + Math.cos(t1) * half, point.y + Math.sin(t1) * half),
          new THREE.Vector2(point.x + Math.cos(t0) * half, point.y + Math.sin(t0) * half),
        );
      }
    }
  }
  const geometry = track(new THREE.BufferGeometry());
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  fixWinding(geometry);
  geometry.computeVertexNormals();
  const mesh = new THREE.Mesh(geometry, track(material));
  mesh.receiveShadow = true;
  return mesh;
}

/** Make every triangle face up so the single-sided material shows it. */
function fixWinding(geometry: THREE.BufferGeometry): void {
  const array = geometry.getAttribute("position").array as Float32Array;
  for (let index = 0; index < array.length; index += 9) {
    const ax = array[index] ?? 0;
    const az = array[index + 2] ?? 0;
    const bx = array[index + 3] ?? 0;
    const bz = array[index + 5] ?? 0;
    const cx = array[index + 6] ?? 0;
    const cz = array[index + 8] ?? 0;
    // Normal Y of (b - a) × (c - a); flip the triangle when it points down.
    const normalY = (bz - az) * (cx - ax) - (bx - ax) * (cz - az);
    if (normalY < 0) {
      for (let k = 0; k < 3; k += 1) {
        const tmp = array[index + 3 + k] ?? 0;
        array[index + 3 + k] = array[index + 6 + k] ?? 0;
        array[index + 6 + k] = tmp;
      }
    }
  }
}

function dashMesh(track: Track, lines: readonly THREE.Vector2[][], y: number): THREE.Mesh {
  const dashes: Array<{ points: THREE.Vector2[]; width: number }> = [];
  for (const line of lines) {
    let carry = 0;
    for (let index = 0; index < line.length - 1; index += 1) {
      const a = line[index];
      const b = line[index + 1];
      if (!a || !b) continue;
      const length = a.distanceTo(b);
      for (let at = carry; at < length; at += 9) {
        const end = Math.min(at + 3.5, length);
        dashes.push({
          points: [a.clone().lerp(b, at / length), a.clone().lerp(b, end / length)],
          width: 0.18,
        });
      }
      carry = (carry - length) % 9;
      if (carry < 0) carry += 9;
    }
  }
  const material = new THREE.MeshBasicMaterial({ color: 0xf2c200 });
  const mesh = ribbonMesh(track, dashes, y, material);
  mesh.receiveShadow = false;
  return mesh;
}

function offsetLine(points: readonly THREE.Vector2[], distance: number): THREE.Vector2[] {
  return points.map((point, index) => {
    const prev = points[Math.max(0, index - 1)] ?? point;
    const next = points[Math.min(points.length - 1, index + 1)] ?? point;
    const dir = new THREE.Vector2().subVectors(next, prev);
    if (dir.lengthSq() < 1e-6) return point.clone();
    dir.normalize();
    return new THREE.Vector2(point.x - dir.y * distance, point.y + dir.x * distance);
  });
}

export function polylineLength(points: readonly THREE.Vector2[]): number {
  let total = 0;
  for (let index = 0; index < points.length - 1; index += 1) {
    const a = points[index];
    const b = points[index + 1];
    if (a && b) total += a.distanceTo(b);
  }
  return total;
}

/** Point and heading at a distance along a polyline. */
export function pointAlong(points: readonly THREE.Vector2[], distance: number): { point: THREE.Vector2; angle: number } {
  let left = distance;
  for (let index = 0; index < points.length - 1; index += 1) {
    const a = points[index];
    const b = points[index + 1];
    if (!a || !b) continue;
    const length = a.distanceTo(b);
    if (left <= length || index === points.length - 2) {
      const t = length > 0 ? Math.min(1, left / length) : 0;
      return { point: a.clone().lerp(b, t), angle: Math.atan2(b.y - a.y, b.x - a.x) };
    }
    left -= length;
  }
  const last = points[points.length - 1] ?? new THREE.Vector2();
  return { point: last.clone(), angle: 0 };
}

function midpoint(points: readonly THREE.Vector2[]): { point: THREE.Vector2; angle: number } {
  return pointAlong(points, polylineLength(points) / 2);
}

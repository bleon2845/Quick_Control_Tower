import gsap from "gsap";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

const FLY_SECONDS = 1.5;
const NUDGE_SECONDS = 0.35;

export type MapPose = {
  x: number;
  y: number;
  z: number;
};

export type PathStep = { camera: MapPose; target: MapPose; duration?: number };

export type MapControls = {
  update: () => void;
  dispose: () => void;
  stop: () => void;
  flyTo: (cameraPosition: MapPose, targetPosition: MapPose, seconds?: number) => void;
  flyPath: (steps: PathStep[], onDone?: () => void) => gsap.core.Timeline | null;
  /** Slide camera and target together by a world offset. */
  shift: (offset: THREE.Vector3, minY?: number) => void;
  /** Move toward (positive) or away from (negative) the target. */
  dolly: (meters: number) => void;
  target: THREE.Vector3;
};

export function createMapControls(
  camera: THREE.PerspectiveCamera,
  dom: HTMLElement,
  target: THREE.Vector3,
  maxDistance = 90,
): MapControls {
  const controls = new OrbitControls(camera, dom);
  controls.target.copy(target);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.screenSpacePanning = true;
  controls.maxPolarAngle = Math.PI / 2.02;
  controls.minDistance = 0.8;
  controls.maxDistance = maxDistance;
  controls.update();

  let flight: gsap.core.Tween | gsap.core.Timeline | null = null;
  let flying = false;

  const release = () => {
    flying = false;
    controls.enabled = true;
    flight = null;
  };

  const snapshot = () => ({
    cx: camera.position.x,
    cy: camera.position.y,
    cz: camera.position.z,
    tx: controls.target.x,
    ty: controls.target.y,
    tz: controls.target.z,
  });

  const apply = (pose: ReturnType<typeof snapshot>) => {
    camera.position.set(pose.cx, pose.cy, pose.cz);
    controls.target.set(pose.tx, pose.ty, pose.tz);
    camera.lookAt(controls.target);
  };

  const flyTo: MapControls["flyTo"] = (cameraPosition, targetPosition, seconds = FLY_SECONDS) => {
    flight?.kill();
    flying = true;
    controls.enabled = false;
    const pose = snapshot();
    flight = gsap.to(pose, {
      cx: cameraPosition.x,
      cy: cameraPosition.y,
      cz: cameraPosition.z,
      tx: targetPosition.x,
      ty: targetPosition.y,
      tz: targetPosition.z,
      duration: seconds,
      ease: seconds <= NUDGE_SECONDS ? "power1.out" : "power2.inOut",
      onUpdate: () => apply(pose),
      onComplete: () => {
        release();
        controls.update();
      },
    });
  };

  return {
    target: controls.target,
    update: () => {
      if (!flying) controls.update();
    },
    stop: () => {
      flight?.kill();
      release();
    },
    flyTo,
    flyPath: (steps, onDone) => {
      flight?.kill();
      if (steps.length === 0) return null;
      flying = true;
      controls.enabled = false;
      const pose = snapshot();
      const timeline = gsap.timeline({
        onComplete: () => {
          release();
          controls.update();
          onDone?.();
        },
      });
      steps.forEach((step, index) => {
        const last = index === steps.length - 1;
        timeline.to(pose, {
          cx: step.camera.x,
          cy: step.camera.y,
          cz: step.camera.z,
          tx: step.target.x,
          ty: step.target.y,
          tz: step.target.z,
          duration: step.duration ?? 4,
          ease: last ? "power2.out" : "sine.inOut",
          onUpdate: () => apply(pose),
        });
      });
      flight = timeline;
      return timeline;
    },
    shift: (offset, minY = 0.4) => {
      const nextCamera = camera.position.clone().add(offset);
      const nextTarget = controls.target.clone().add(offset);
      if (nextCamera.y < minY) {
        const lift = minY - nextCamera.y;
        nextCamera.y += lift;
        nextTarget.y += lift;
      }
      flyTo(nextCamera, nextTarget, NUDGE_SECONDS);
    },
    dolly: (meters) => {
      const direction = new THREE.Vector3().subVectors(controls.target, camera.position);
      const distance = direction.length();
      const step = Math.min(meters, distance - controls.minDistance);
      if (Math.abs(step) < 0.01) return;
      const nextCamera = camera.position.clone().add(direction.normalize().multiplyScalar(step));
      flyTo(nextCamera, controls.target.clone(), NUDGE_SECONDS);
    },
    dispose: () => {
      flight?.kill();
      controls.dispose();
    },
  };
}

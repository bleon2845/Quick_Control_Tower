import gsap from "gsap";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

const FLY_SECONDS = 1.5;

export type MapPose = {
  x: number;
  y: number;
  z: number;
};

export type MapControls = {
  update: () => void;
  dispose: () => void;
  flyTo: (cameraPosition: MapPose, targetPosition: MapPose) => void;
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
  controls.maxPolarAngle = Math.PI / 2.05;
  controls.minDistance = 3;
  controls.maxDistance = maxDistance;
  controls.update();

  let flight: gsap.core.Tween | null = null;
  let flying = false;

  return {
    update: () => {
      if (!flying) controls.update();
    },
    flyTo: (cameraPosition, targetPosition) => {
      flight?.kill();
      flying = true;
      controls.enabled = false;
      const pose = {
        cx: camera.position.x,
        cy: camera.position.y,
        cz: camera.position.z,
        tx: controls.target.x,
        ty: controls.target.y,
        tz: controls.target.z,
      };
      flight = gsap.to(pose, {
        cx: cameraPosition.x,
        cy: cameraPosition.y,
        cz: cameraPosition.z,
        tx: targetPosition.x,
        ty: targetPosition.y,
        tz: targetPosition.z,
        duration: FLY_SECONDS,
        ease: "power2.inOut",
        onUpdate: () => {
          camera.position.set(pose.cx, pose.cy, pose.cz);
          controls.target.set(pose.tx, pose.ty, pose.tz);
          camera.lookAt(controls.target);
        },
        onComplete: () => {
          flying = false;
          controls.enabled = true;
          controls.update();
          flight = null;
        },
      });
    },
    dispose: () => {
      flight?.kill();
      controls.dispose();
    },
  };
}

import { easeInOut, progress } from "media-film/kit";
import { createSky, createSpot, placeSpot, reflectedRoom } from "media-film/lights";
import { crankLook, steppedTime, tapeLook } from "media-film/looks";
import { box, createKitbash, paint, rod, smoothLathe, speckle, tube } from "media-film/modelling";
import { createOperator } from "media-film/operator";
import { createStamp } from "media-film/stamp";
import { cut, cuts, duration, ending, hits, tearing } from "./timeline.js";

const stamp = createStamp((time) => ({
  lines: [`PM 11:59:${String(50 + Math.floor(time)).padStart(2, "0")}`, "DEC 31 1999"],
}));

const mug = [0, 0.6, 0];
const aimCamera = createOperator({
  duration,
  cuts,
  kicks: [{ time: cut + 0.02, strength: 0.6 }],
  keys: [
    { time: 0, position: [2.5, 2.6, 7], target: [1.4, 0.6, 0], fov: 32, focusStart: 2 },
    { time: 1.6, position: [0.4, 2, 7], target: mug, fov: 17 },
    { time: cut, position: [0.4, 2, 7], target: mug, fov: 26 },
    { time: 6.5, position: [-0.8, 1.7, 5.4], target: mug, fov: 26, tremor: 0.7 },
  ],
});

export const film = {
  width: 1920,
  height: 1080,
  fps: 60,
  duration,
  cuts,
  hits,
  loop: false,
  samples: 24,
  shutter: 0.55,
  finish: (time) => ({ exposure: time < cut ? 1.1 : 2.2, bloom: 0.25, vignette: 0.2, grain: 0 }),
  look: (time) =>
    time < cut
      ? tapeLook({ tear: progress(time, tearing, cut) ** 2, overlay: stamp(time) })
      : crankLook({ iris: 1.25 - 1.27 * easeInOut(progress(time, ending, ending + 0.9), 2) }),
};

export async function createFilm(shot) {
  const { THREE } = shot;
  const camera = new THREE.PerspectiveCamera(30, shot.aspect, 0.1, 120);
  const scene = new THREE.Scene();
  const material = (options) => new THREE.MeshStandardMaterial(options);
  const grain = speckle(512, { repeat: [3, 3], blur: 0.6 });
  const label = paint(1024, 512, (context) => {
    context.fillStyle = "#a02c22";
    context.fillRect(0, 0, 1024, 512);
    context.fillStyle = "#f4ead2";
    context.textAlign = "center";
    context.font = "800 210px Helvetica Neue, sans-serif";
    context.fillText("HI", 512, 325);
  });
  const glaze = material({ color: 0xa02c22, roughness: 0.2 });
  const parts = createKitbash();
  parts.add(material({ color: 0x5c3620, roughness: 0.5, bumpMap: grain }), box(14, 0.4, 8, 0.08), { at: [0, -0.2, 0] });
  parts.add(material({ color: 0x858070, roughness: 0.95 }), new THREE.PlaneGeometry(40, 20), { at: [0, 5, -4] });
  parts.add(glaze, smoothLathe([[0, 0.02], [0.48, 0.03], [0.54, 0.1], [0.54, 1.1], [0.51, 1.15], [0.47, 1.1], [0.46, 0.2], [0, 0.14]]));
  parts.add(material({ map: label, roughness: 0.2 }), rod(0.56, 0.86, 64), { at: [0, 0.6, 0], turn: [0, Math.PI, 0] });
  parts.add(glaze, tube([[0.5, 0.95, 0], [0.8, 0.97, 0], [0.9, 0.62, 0], [0.8, 0.3, 0], [0.5, 0.26, 0]], 0.075));
  parts.build(scene);
  scene.environment = reflectedRoom(shot.renderer, [
    { at: [12, 11, 6], size: [8, 8], color: 0xffd2a0, strength: 6 },
    { at: [-13, 9, -4], size: [9, 12], color: 0x6f8dff, strength: 2 },
  ], 0x100f0f);
  scene.environmentIntensity = 0.5;
  const lamp = createSpot(scene, { color: 0xffb870, intensity: 130, angle: 0.9, size: 2048 });
  const placeSky = createSky(scene, 0xaab4e0, 0.5);

  return (time) => {
    const moment = time < cut ? time : Math.max(cut, steppedTime(shot, time));
    const { focus } = aimCamera(camera, moment);
    placeSpot(lamp, [3.4, 5, 3], [0, 0.4, 0], [0.4, 0.4, 0.4], shot.scatter(0));
    placeSky(shot.scatter(4));
    shot.background(0x020206);
    shot.render(scene, camera, { focus, aperture: 0.055 });
  };
}

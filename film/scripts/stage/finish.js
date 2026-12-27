import * as THREE from "three";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import {
  accumulateFragmentShader,
  finishFragmentShader,
  fullScreenVertexShader,
} from "./shaders.js";
import { lookDefaults, lookShaders } from "./looks.js";

const defaultFinish = {
  exposure: 1,
  bloom: 0.35,
  bloomRadius: 0.6,
  bloomThreshold: 1,
  aberration: 0.001,
  vignette: 0.35,
  grain: 0.03,
  flash: 0,
  flashColor: 0xffffff,
};

const flatCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

function fullScreenPlane(material) {
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  plane.frustumCulled = false;
  return plane;
}

export function createAverage(renderer, sampleTarget, averageTarget) {
  const material = new THREE.ShaderMaterial({
    uniforms: {
      sampleImage: { value: sampleTarget.texture },
      weight: { value: 1 },
    },
    vertexShader: fullScreenVertexShader,
    fragmentShader: accumulateFragmentShader,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneFactor,
    depthTest: false,
    depthWrite: false,
    transparent: true,
  });
  const plane = fullScreenPlane(material);
  return {
    begin(sampleCount) {
      renderer.setRenderTarget(averageTarget);
      renderer.setClearColor(0x000000, 0);
      renderer.clear();
      material.uniforms.weight.value = 1 / sampleCount;
    },
    add() {
      renderer.setRenderTarget(averageTarget);
      renderer.render(plane, flatCamera);
    },
  };
}

function createBloom(renderer, averageTarget, width, height) {
  const pass = new UnrealBloomPass(new THREE.Vector2(width, height), 0, 0, 0);
  pass.renderToScreen = false;
  pass.setSize(width, height);
  return (finish) => {
    if (!(finish.bloom > 0)) return;
    pass.strength = finish.bloom;
    pass.radius = finish.bloomRadius;
    pass.threshold = finish.bloomThreshold;
    pass.render(renderer, null, averageTarget, 0, false);
  };
}

function createLookPass(renderer, picture, width, height) {
  const planes = {};
  const clearOverlay = new THREE.DataTexture(new Uint8Array(4), 1, 1);
  clearOverlay.needsUpdate = true;
  const createPlane = (name) =>
    fullScreenPlane(
      new THREE.ShaderMaterial({
        uniforms: {
          picture: { value: picture },
          overlay: { value: clearOverlay },
          size: { value: new THREE.Vector2(width, height) },
          frameSeed: { value: 0 },
          time: { value: 0 },
          ...Object.fromEntries(
            Object.entries(lookDefaults[name]).map(([key, value]) => [
              key,
              { value: Array.isArray(value) ? new THREE.Vector2(...value) : value },
            ]),
          ),
        },
        vertexShader: fullScreenVertexShader,
        fragmentShader: lookShaders[name],
        depthTest: false,
        depthWrite: false,
      }),
    );
  return (look, time, frame) => {
    if (!lookShaders[look.name]) throw new Error(`There is no look named ${look.name}`);
    planes[look.name] ??= createPlane(look.name);
    const { uniforms } = planes[look.name].material;
    for (const [key, value] of Object.entries({ ...lookDefaults[look.name], ...look })) {
      if (key === "name" || key === "overlay") continue;
      if (Array.isArray(value)) uniforms[key].value.set(...value);
      else uniforms[key].value = value;
    }
    uniforms.overlay.value = look.overlay ?? clearOverlay;
    uniforms.time.value = time;
    uniforms.frameSeed.value = frame % 997;
    renderer.setRenderTarget(null);
    renderer.clear();
    renderer.render(planes[look.name], flatCamera);
  };
}

export function createFinish(renderer, averageTarget, width, height) {
  const applyBloom = createBloom(renderer, averageTarget, width, height);
  const uniforms = {
    averagedImage: { value: averageTarget.texture },
    exposure: { value: 1 },
    aberration: { value: 0 },
    vignette: { value: 0 },
    grain: { value: 0 },
    flash: { value: 0 },
    flashColor: { value: new THREE.Color() },
    frameSeed: { value: 0 },
  };
  const plane = fullScreenPlane(
    new THREE.ShaderMaterial({
      uniforms,
      vertexShader: fullScreenVertexShader,
      fragmentShader: finishFragmentShader,
      depthTest: false,
      depthWrite: false,
    }),
  );
  const pictureTarget = new THREE.WebGLRenderTarget(width, height, {
    type: THREE.HalfFloatType,
    depthBuffer: false,
  });
  const applyLook = createLookPass(renderer, pictureTarget.texture, width, height);
  return (film, frame) => {
    const look = film.look?.(frame / film.fps);
    const finish = { ...defaultFinish, ...film.finish?.(frame / film.fps) };
    applyBloom(finish);
    for (const name of ["exposure", "aberration", "vignette", "grain", "flash"])
      uniforms[name].value = finish[name];
    uniforms.flashColor.value.set(finish.flashColor).convertLinearToSRGB();
    uniforms.frameSeed.value = frame % 997;
    renderer.setRenderTarget(look ? pictureTarget : null);
    renderer.clear();
    renderer.render(plane, flatCamera);
    if (look) applyLook(look, frame / film.fps, frame);
  };
}

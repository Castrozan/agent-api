import * as THREE from "three";

export function createSpot(scene, { color, intensity, angle, penumbra = 0.6, size = 1024, radius = 3, near = 0.3, far = 40 }) {
  const light = new THREE.SpotLight(color, intensity, 0, angle, penumbra, 2);
  light.castShadow = true;
  light.shadow.mapSize.set(size, size);
  light.shadow.camera.near = near;
  light.shadow.camera.far = far;
  light.shadow.bias = -0.0004;
  light.shadow.normalBias = 0.025;
  light.shadow.radius = radius;
  scene.add(light, light.target);
  return light;
}

export function createSky(scene, color, intensity) {
  const light = new THREE.DirectionalLight(color, intensity);
  light.castShadow = true;
  light.shadow.mapSize.set(2048, 2048);
  Object.assign(light.shadow.camera, { left: -10, right: 10, top: 10, bottom: -10, near: 1, far: 60 });
  light.shadow.bias = -0.0005;
  light.shadow.normalBias = 0.04;
  light.shadow.radius = 4;
  scene.add(light, light.target);
  light.target.position.set(0, 1.5, 0);
  return (point) => {
    const angle = point[0] * Math.PI * 2;
    const height = 0.12 + 0.88 * point[1];
    const flat = Math.sqrt(1 - height * height);
    light.position.set(
      Math.cos(angle) * flat * 24,
      1.5 + height * 24,
      Math.abs(Math.sin(angle)) * flat * 24 - 4,
    );
  };
}

export function placeSpot(light, position, target, spread, point) {
  const angle = point[0] * Math.PI * 2;
  const radius = Math.sqrt(point[1]);
  light.position.set(
    position[0] + Math.cos(angle) * radius * spread[0],
    position[1] + Math.sin(angle) * radius * spread[1],
    position[2] + Math.sin(angle) * radius * (spread[2] ?? 0),
  );
  light.target.position.set(...target);
}

export function reflectedRoom(renderer, panels, ambient) {
  const scene = new THREE.Scene();
  scene.add(
    new THREE.Mesh(
      new THREE.SphereGeometry(30, 32, 16),
      new THREE.MeshBasicMaterial({ color: ambient, side: THREE.BackSide }),
    ),
  );
  for (const { at, size, color, strength } of panels) {
    const panel = new THREE.Mesh(
      new THREE.PlaneGeometry(...size),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(strength), side: THREE.DoubleSide }),
    );
    panel.position.set(...at);
    panel.lookAt(0, 0, 0);
    scene.add(panel);
  }
  const generator = new THREE.PMREMGenerator(renderer);
  const { texture } = generator.fromScene(scene, 0.01);
  generator.dispose();
  return texture;
}

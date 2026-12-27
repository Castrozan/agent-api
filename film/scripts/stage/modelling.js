import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { seededRandom } from "./kit.js";

const placed = ({ at = [0, 0, 0], turn = [0, 0, 0], scale = 1 } = {}) =>
  new THREE.Matrix4().compose(
    new THREE.Vector3(...at),
    new THREE.Quaternion().setFromEuler(new THREE.Euler(...turn)),
    Array.isArray(scale) ? new THREE.Vector3(...scale) : new THREE.Vector3(scale, scale, scale),
  );

export function createKitbash() {
  const groups = new Map();
  const frames = [new THREE.Matrix4()];
  const kitbash = {
    add(material, geometry, place) {
      const piece = geometry.index ? geometry.toNonIndexed() : geometry.clone();
      for (const name of Object.keys(piece.attributes))
        if (!["position", "normal", "uv"].includes(name)) piece.deleteAttribute(name);
      piece.applyMatrix4(frames.at(-1).clone().multiply(placed(place)));
      if (!groups.has(material)) groups.set(material, []);
      groups.get(material).push(piece);
      return kitbash;
    },
    within(place, build) {
      frames.push(frames.at(-1).clone().multiply(placed(place)));
      build(kitbash);
      frames.pop();
      return kitbash;
    },
    build(parent) {
      return [...groups].map(([material, pieces]) => {
        const mesh = new THREE.Mesh(mergeGeometries(pieces), material);
        mesh.castShadow = !material.transparent && !material.userData.noShadow;
        mesh.receiveShadow = true;
        parent.add(mesh);
        return mesh;
      });
    },
  };
  return kitbash;
}

export const box = (width, height, depth, radius = 0.04, segments = 3) =>
  new RoundedBoxGeometry(
    width,
    height,
    depth,
    segments,
    Math.min(radius, width / 2.01, height / 2.01, depth / 2.01),
  );

export const rod = (radius, length, sides = 32, topRadius = radius) =>
  new THREE.CylinderGeometry(topRadius, radius, length, sides);

export const lathe = (points, sides = 64) =>
  new THREE.LatheGeometry(
    points.map(([radius, height]) => new THREE.Vector2(radius, height)),
    sides,
  );

export const smoothLathe = (points, steps = 60, sides = 64) =>
  new THREE.LatheGeometry(
    new THREE.SplineCurve(
      points.map(([radius, height]) => new THREE.Vector2(radius, height)),
    ).getPoints(steps),
    sides,
  );

export const tube = (points, radius = 0.05, steps = 48, sides = 10) =>
  new THREE.TubeGeometry(
    new THREE.CatmullRomCurve3(points.map((point) => new THREE.Vector3(...point))),
    steps,
    radius,
    sides,
  );

export function roundedShape(width, height, radius) {
  const shape = new THREE.Shape();
  const right = width / 2;
  const top = height / 2;
  shape.moveTo(-right + radius, -top);
  shape.lineTo(right - radius, -top);
  shape.absarc(right - radius, -top + radius, radius, -Math.PI / 2, 0);
  shape.lineTo(right, top - radius);
  shape.absarc(right - radius, top - radius, radius, 0, Math.PI / 2);
  shape.lineTo(-right + radius, top);
  shape.absarc(-right + radius, top - radius, radius, Math.PI / 2, Math.PI);
  shape.lineTo(-right, -top + radius);
  shape.absarc(-right + radius, -top + radius, radius, Math.PI, Math.PI * 1.5);
  return shape;
}

export function ring(width, height, radius, hole, depth, bevel = 0.04) {
  const shape = roundedShape(width, height, radius);
  const opening = roundedShape(hole.width, hole.height, hole.radius);
  if (hole.y || hole.x)
    shape.holes.push(
      new THREE.Path(
        opening
          .getPoints(12)
          .map((point) => new THREE.Vector2(point.x + (hole.x ?? 0), point.y + (hole.y ?? 0))),
      ),
    );
  else shape.holes.push(opening);
  return new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelSize: bevel,
    bevelThickness: bevel,
    bevelSegments: 4,
    curveSegments: 12,
  });
}

export function loft(sections, corner = 10) {
  const positions = [];
  const uvs = [];
  const indices = [];
  const outline = (section) =>
    roundedShape(section.width, section.height, section.radius).getPoints(corner);
  const around = outline(sections[0]).length;
  sections.forEach((section, row) => {
    const points = outline(section);
    points.forEach((point, column) => {
      positions.push(point.x + (section.x ?? 0), point.y + (section.y ?? 0), section.z);
      uvs.push(column / (around - 1), row / (sections.length - 1));
    });
  });
  for (let row = 0; row < sections.length - 1; row += 1)
    for (let column = 0; column < around - 1; column += 1) {
      const first = row * around + column;
      const next = first + around;
      indices.push(first, first + 1, next, first + 1, next + 1, next);
    }
  for (const [row, flip] of [
    [0, true],
    [sections.length - 1, false],
  ]) {
    const center = positions.length / 3;
    const section = sections[row];
    positions.push(section.x ?? 0, section.y ?? 0, section.z);
    uvs.push(0.5, 0.5);
    for (let column = 0; column < around - 1; column += 1) {
      const first = row * around + column;
      indices.push(center, ...(flip ? [first + 1, first] : [first, first + 1]));
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

export function paint(width, height, draw, { color = true, repeat, seed = 1 } = {}) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", { willReadFrequently: false });
  draw(context, seededRandom(seed), width, height);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  texture.anisotropy = 16;
  if (repeat) {
    texture.wrapS = THREE.RepeatWrapping;
    texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(...repeat);
  }
  return texture;
}

export function speckle(size, { low = 90, high = 165, blur = 0, repeat, seed = 5 } = {}) {
  return paint(
    size,
    size,
    (context, random) => {
      const image = context.createImageData(size, size);
      for (let index = 0; index < image.data.length; index += 4) {
        const value = low + (high - low) * random();
        image.data.set([value, value, value, 255], index);
      }
      context.putImageData(image, 0, 0);
      if (blur) {
        context.filter = `blur(${blur}px) contrast(${1 + blur})`;
        context.drawImage(context.canvas, 0, 0);
      }
    },
    { color: false, repeat, seed },
  );
}

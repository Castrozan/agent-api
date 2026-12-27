import * as THREE from "three";
import { seededRandom } from "./kit.js";

const stepsPerSecond = 240;
const channels = ["x", "y", "z", "aimX", "aimY", "aimZ", "roll", "fov", "focus"];

function wander(seed, bands) {
  const random = seededRandom(seed);
  const waves = bands.flatMap(([frequency, amount]) =>
    [0.71, 1, 1.37].map((ratio) => ({
      speed: frequency * ratio * (0.94 + 0.12 * random()) * Math.PI * 2,
      phase: random() * Math.PI * 2,
      amount: amount / 1.8,
    })),
  );
  return (time) =>
    waves.reduce(
      (total, wave) => total + wave.amount * Math.sin(time * wave.speed + wave.phase),
      0,
    );
}

function createSpring(value, frequency, damping) {
  const angular = frequency * Math.PI * 2;
  return {
    value,
    speed: 0,
    follow(target, step) {
      this.speed +=
        (angular * angular * (target - this.value) - 2 * damping * angular * this.speed) *
        step;
      this.value += this.speed * step;
      return this.value;
    },
  };
}

function keyAt(keys, time) {
  let current = keys[0];
  for (const key of keys) if (key.time <= time) current = key;
  return current;
}

function motorZoom(current, target, speed, step) {
  const wanted = Math.log(target / current);
  const largest = speed * step;
  return current * Math.exp(Math.max(-largest, Math.min(largest, wanted * step * 7)));
}

export function createOperator({
  keys,
  duration,
  cuts = [],
  kicks = [],
  seed = 7,
  weight = 1,
  tremor = 1,
  zoomSpeed = 0.55,
  focusSpeed = 1.3,
  focusHunt = 0.32,
}) {
  const count = Math.ceil(duration * stepsPerSecond) + 2;
  const track = Object.fromEntries(
    channels.map((name) => [name, new Float32Array(count)]),
  );
  const step = 1 / stepsPerSecond;
  const body = [0, 1, 2].map((axis) =>
    wander(seed + axis, [
      [0.23, 0.05],
      [0.61, 0.018],
      [1.7, 0.004],
    ]),
  );
  const hand = [3, 4, 5].map((axis) =>
    wander(seed + axis, [
      [0.31, 0.011],
      [0.9, 0.0045],
      [2.3, 0.0016],
      [7.5, 0.00042],
    ]),
  );
  const startsAt = (time) => [0, ...cuts].some((cut) => Math.abs(cut - time) < step / 2);
  const kicksLeft = [...kicks].sort((first, second) => first.time - second.time);
  let springs;
  let fov;

  for (let index = 0; index < count; index += 1) {
    const time = index * step;
    const key = keyAt(keys, time + step / 2);
    const focusPoint = key.focus ?? key.target;
    if (startsAt(time)) {
      springs = {
        position: key.position.map((value) => createSpring(value, 0.42 / weight, 0.86)),
        aim: key.target.map((value) => createSpring(value, 0.72 / weight, 0.62)),
        roll: createSpring(key.roll ?? 0, 0.6 / weight, 0.5),
        focus: createSpring(1 / (key.focusStart ?? 8), focusSpeed, focusHunt),
      };
      fov = key.fovStart ?? key.fov;
    }
    while (kicksLeft.length && kicksLeft[0].time <= time) {
      const kick = kicksLeft.shift();
      const strength = kick.strength ?? 1;
      springs.aim[0].speed += 1.4 * strength;
      springs.aim[1].speed += 3.2 * strength;
      springs.roll.speed += 0.35 * strength;
      springs.position[2].speed += 1.1 * strength;
    }
    const shake = (key.tremor ?? 1) * tremor;
    const position = springs.position.map(
      (spring, axis) => spring.follow(key.position[axis], step) + body[axis](time) * shake,
    );
    const aim = springs.aim.map((spring, axis) => spring.follow(key.target[axis], step));
    const reach = Math.hypot(...aim.map((value, axis) => value - position[axis]));
    aim.forEach((value, axis) => {
      aim[axis] = value + hand[axis](time) * shake * reach;
    });
    fov = motorZoom(fov, key.fov, key.zoomSpeed ?? zoomSpeed, step);
    const distance = Math.hypot(
      ...focusPoint.map((value, axis) => value - position[axis]),
    );
    const focus = 1 / Math.max(0.01, springs.focus.follow(1 / distance, step));
    const values = [
      ...position,
      ...aim,
      springs.roll.follow(key.roll ?? 0, step) + hand[2](time * 0.7 + 9) * shake * 1.4,
      fov,
      focus,
    ];
    channels.forEach((name, channel) => {
      track[name][index] = values[channel];
    });
  }

  const up = new THREE.Vector3(0, 0, 1);
  const turn = new THREE.Quaternion();
  const read = (name, time) => {
    const place = Math.max(0, Math.min(count - 2, time * stepsPerSecond));
    const low = Math.floor(place);
    const values = track[name];
    return values[low] + (values[low + 1] - values[low]) * (place - low);
  };

  const point = (names, time) => new THREE.Vector3(...names.map((name) => read(name, time)));
  const standing = (time) => point(["x", "y", "z"], time);
  const facing = (time) =>
    point(["aimX", "aimY", "aimZ"], time).sub(standing(time)).normalize();

  aimCamera.motion = (time) => {
    const later = Math.min(time + 1 / 60, duration);
    const earlier = later - 1 / 60;
    return {
      walk: standing(later).distanceTo(standing(earlier)) * 60,
      turn: facing(later).angleTo(facing(earlier)) * 60,
      zoom: Math.abs(Math.log(read("fov", later) / read("fov", earlier))) * 60,
    };
  };

  aimCamera.hear = (place, time) => {
    const away = new THREE.Vector3(...place).sub(standing(time));
    const right = facing(time).cross(new THREE.Vector3(0, 1, 0)).normalize();
    return { distance: away.length(), pan: away.normalize().dot(right) };
  };

  return aimCamera;

  function aimCamera(camera, time) {
    camera.position.set(read("x", time), read("y", time), read("z", time));
    camera.lookAt(read("aimX", time), read("aimY", time), read("aimZ", time));
    camera.quaternion.multiply(turn.setFromAxisAngle(up, read("roll", time)));
    camera.fov = read("fov", time);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    return { focus: read("focus", time) };
  };
}

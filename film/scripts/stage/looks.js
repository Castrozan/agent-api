const shared = `
uniform sampler2D picture;
uniform sampler2D overlay;
uniform vec2 size;
uniform float frameSeed;
uniform float time;
varying vec2 position01;
float hash(vec2 point) {
  vec3 mixed = fract(vec3(point.xyx) * 0.1031);
  mixed += dot(mixed, mixed.yzx + 33.33);
  return fract((mixed.x + mixed.y) * mixed.z);
}
float smoothNoise(vec2 point) {
  vec2 cell = floor(point);
  vec2 part = fract(point);
  part = part * part * (3.0 - 2.0 * part);
  return mix(
    mix(hash(cell), hash(cell + vec2(1.0, 0.0)), part.x),
    mix(hash(cell + vec2(0.0, 1.0)), hash(cell + vec2(1.0, 1.0)), part.x),
    part.y
  );
}
`;

const tape = `${shared}
uniform float wear;
uniform float tear;
uniform float smear;
uniform float saturation;
const mat3 toYiq = mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312);
const mat3 toRgb = mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703);
const float lines = 540.0;
vec3 source(vec2 place) {
  vec3 color = texture2D(picture, place).rgb;
  vec4 text = texture2D(overlay, vec2(place.x, 1.0 - place.y));
  return mix(color, text.rgb, text.a);
}
void main() {
  vec2 place = vec2(position01.x, position01.y);
  float line = floor(place.y * lines);
  float within = fract(place.y * lines);
  vec2 pixel = 1.0 / size;
  float shift = (hash(vec2(line, frameSeed)) - 0.5) * 0.9 * wear;
  shift += (smoothNoise(vec2(line * 0.045, frameSeed * 0.37)) - 0.5) * 2.2 * wear;
  float switching = smoothstep(lines - 9.0, lines - 1.0, line);
  shift += switching * (26.0 + 34.0 * hash(vec2(line, frameSeed + 3.0)));
  float bandCenter = fract(0.18 + time * 1.7);
  float band = exp(-pow((place.y - bandCenter) * 7.0, 2.0)) * tear;
  float wave = smoothNoise(vec2(line * 0.021, frameSeed * 0.61)) - 0.5;
  shift += tear * tear * wave * 420.0;
  shift += band * (hash(vec2(floor(line / 3.0), frameSeed)) - 0.5) * 340.0;
  float roll = tear > 0.55 ? (tear - 0.55) * 0.5 * smoothNoise(vec2(frameSeed * 0.3, 4.0)) : 0.0;
  vec2 base = vec2(place.x + shift * pixel.x, fract((line + 0.5 + (within - 0.5) * 0.9) / lines + roll));
  float luma = 0.0;
  float broad = 0.0;
  vec2 chroma = vec2(0.0);
  float chromaWeight = 0.0;
  for (int index = -4; index <= 4; index += 1) {
    float offset = float(index);
    vec3 near = toYiq * source(base + vec2(offset * 0.85 * pixel.x, 0.0));
    luma += near.x * exp(-offset * offset * 0.42);
    vec3 far = toYiq * source(base + vec2((offset * 4.6 - 5.0) * pixel.x, 0.0));
    broad += far.x;
    float share = exp(-offset * offset * 0.09);
    chroma += far.yz * share;
    chromaWeight += share;
  }
  luma /= 2.733;
  broad /= 9.0;
  chroma /= chromaWeight;
  float behind = (toYiq * source(base - vec2(3.4 * pixel.x, 0.0))).x;
  float ahead = (toYiq * source(base + vec2(3.4 * pixel.x, 0.0))).x;
  float above = (toYiq * source(base + vec2(0.0, 2.0 * pixel.y))).x;
  luma += clamp(luma - 0.5 * (behind + ahead), -0.2, 0.2) * 0.55;
  luma += clamp(luma - above, -0.15, 0.15) * 0.3;
  float streak = 0.0;
  for (int index = 0; index < 28; index += 1) {
    vec3 column = texture2D(picture, vec2(base.x, (float(index) + 0.5) / 28.0)).rgb;
    streak += smoothstep(0.93, 1.0, min(column.r, min(column.g, column.b)));
  }
  luma += streak / 28.0 * smear;
  float dark = 1.0 - smoothstep(0.0, 0.75, luma);
  float grain = smoothNoise(vec2(gl_FragCoord.x * 0.42 + frameSeed * 71.0, line + frameSeed * 13.0)) - 0.5;
  luma += grain * (0.045 + 0.075 * dark) * wear;
  vec2 blotch = vec2(
    smoothNoise(vec2(gl_FragCoord.x * 0.045 + frameSeed * 31.0, line * 0.4 + frameSeed * 7.0)),
    smoothNoise(vec2(gl_FragCoord.x * 0.045 - frameSeed * 17.0, line * 0.4 + frameSeed * 11.0))
  ) - 0.5;
  chroma = chroma * saturation * (1.0 - 0.85 * tear) + blotch * 0.06 * wear * (0.35 + dark);
  float dropRow = hash(vec2(line * 1.7, frameSeed * 3.1));
  float dropStart = hash(vec2(line, frameSeed * 5.3));
  float drop = step(1.0 - 0.0011 * wear - 0.05 * band - 0.02 * tear, dropRow);
  drop *= smoothstep(dropStart, dropStart + 0.004, place.x) * (1.0 - smoothstep(dropStart + 0.03, dropStart + 0.16, place.x));
  float snow = step(0.62, hash(vec2(floor(gl_FragCoord.x / 5.0), line + frameSeed * 19.0)));
  luma = mix(luma, 0.85, drop * 0.8);
  luma = mix(luma, snow * 0.8, clamp(band * 0.75 + switching * 0.35, 0.0, 1.0));
  luma = 0.035 + luma * 0.955;
  luma *= 1.0 - 0.055 * step(0.5, within);
  gl_FragColor = vec4(clamp(toRgb * vec3(luma, chroma), 0.0, 1.0), 1.0);
}`;

const crank = `${shared}
uniform float wear;
uniform float iris;
uniform vec2 irisCenter;
uniform float gate;
uniform float cadence;
float photograph(vec2 place) {
  vec3 color = texture2D(picture, place).rgb;
  return dot(color, vec3(0.16, 0.5, 0.34));
}
void main() {
  float exposure = floor(time * cadence + 0.001);
  vec2 weave = vec2(
    smoothNoise(vec2(exposure * 0.53, 1.0)) - 0.5 + (hash(vec2(exposure, 2.0)) - 0.5) * 0.35,
    smoothNoise(vec2(exposure * 0.41, 7.0)) - 0.5 + (hash(vec2(exposure, 5.0)) - 0.5) * 0.5
  ) * 0.0055 * wear;
  vec2 place = position01 + weave;
  vec2 pixel = 1.0 / size;
  vec2 fromCenter = position01 - 0.5;
  float edge = dot(fromCenter, fromCenter);
  float light = 0.0;
  float halo = 0.0;
  for (int index = 0; index < 12; index += 1) {
    float angle = float(index) * 2.39996;
    float radius = sqrt((float(index) + 0.5) / 12.0);
    vec2 direction = vec2(cos(angle), sin(angle)) * radius;
    light += photograph(place + direction * pixel * (1.3 + edge * 9.0));
    halo += photograph(place + direction * pixel * 30.0);
  }
  light /= 12.0;
  halo /= 12.0;
  light += max(0.0, halo - 0.42) * 0.42;
  light *= 1.0 + (hash(vec2(exposure, 11.0)) - 0.5) * 0.17 * wear
    + (smoothNoise(vec2(exposure * 0.23, 3.0)) - 0.5) * 0.22 * wear;
  light *= 1.0 - 0.13 * wear * smoothNoise(vec2(position01.y * 1.5 + exposure * 0.7, exposure * 0.31));
  light = clamp(light, 0.0, 1.2);
  light = mix(light, light * light * (3.0 - 2.0 * min(light, 1.0)), 0.55);
  vec2 cell = gl_FragCoord.xy / 2.1;
  float grain = smoothNoise(cell + exposure * 37.0) + smoothNoise(cell * 0.47 + exposure * 19.0) - 1.0;
  light += grain * 0.105 * wear * (0.45 + light * (1.0 - light) * 2.0);
  for (int index = 0; index < 5; index += 1) {
    float number = float(index);
    float epoch = floor(exposure / (5.0 + number * 4.0));
    float present = step(0.52, hash(vec2(number * 7.0, epoch)));
    float across = hash(vec2(number, epoch + 9.0)) + (smoothNoise(vec2(exposure * 0.7, number)) - 0.5) * 0.006;
    float wide = (0.35 + 0.9 * hash(vec2(epoch, number + 4.0))) * pixel.x;
    float line = exp(-pow((position01.x - across) / wide, 2.0));
    float broken = smoothstep(0.25, 0.5, smoothNoise(vec2(position01.y * 6.0, exposure * 0.5 + number * 9.0)));
    light += line * present * broken * (number < 2.0 ? -0.35 : 0.32) * wear;
  }
  for (int index = 0; index < 7; index += 1) {
    float number = float(index);
    vec2 spot = vec2(hash(vec2(exposure, number)), hash(vec2(number + 40.0, exposure)));
    float present = step(0.6, hash(vec2(exposure * 1.3, number + 80.0)));
    vec2 away = (position01 - spot) * vec2(size.x / size.y, 1.0);
    float angle = atan(away.y, away.x);
    float radius = 0.0016 + 0.0065 * pow(hash(vec2(number, exposure + 60.0)), 4.0);
    radius *= 0.7 + 0.6 * smoothNoise(vec2(angle * 1.7 + number, exposure));
    float blot = 1.0 - smoothstep(radius * 0.7, radius, length(away));
    light = mix(light, number < 4.0 ? 0.03 : 0.95, blot * present * 0.85 * wear);
  }
  light *= 1.0 - smoothstep(0.12, 0.5, edge) * 0.62;
  vec2 frame = abs(fromCenter + weave * 0.5) * vec2(size.x / size.y, 1.0);
  vec2 halfGate = vec2(gate * 0.5, 0.5) * 0.965;
  float corner = 0.055;
  vec2 outside = max(frame - halfGate + corner, 0.0);
  float ragged = (smoothNoise(position01 * 90.0) - 0.5) * 0.004;
  float mask = 1.0 - smoothstep(corner - 0.004, corner + 0.004, length(outside) + ragged);
  float opening = length((position01 - irisCenter) * vec2(size.x / size.y, 1.0));
  mask *= 1.0 - smoothstep(iris - 0.03, iris + 0.012, opening);
  vec3 shadow = vec3(0.045, 0.034, 0.028);
  vec3 middle = vec3(0.57, 0.5, 0.415);
  vec3 bright = vec3(0.985, 0.945, 0.855);
  light = clamp(light, 0.0, 1.0);
  vec3 toned = light < 0.5 ? mix(shadow, middle, light * 2.0) : mix(middle, bright, light * 2.0 - 1.0);
  gl_FragColor = vec4(mix(vec3(0.008, 0.007, 0.006), toned, mask), 1.0);
}`;

export const lookShaders = { tape, crank };

export const lookDefaults = {
  tape: { wear: 1, tear: 0, smear: 0.5, saturation: 0.92 },
  crank: { wear: 1, iris: 2, irisCenter: [0.5, 0.5], gate: 1.5, cadence: 16 },
};

export const tapeLook = (options = {}) => ({ name: "tape", ...options });

export const crankLook = (options = {}) => ({ name: "crank", ...options });

export function steppedTime(shot, time, cadence = 16) {
  const held = Math.floor(shot.frameTime * cadence + 0.001) / cadence;
  return held + (time - shot.frameTime);
}

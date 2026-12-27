import { createMixer } from "media-film/mixer";
import { noiseHit, stream, sweep } from "media-film/instruments";
import { cut, duration, tearing } from "./timeline.js";

export async function score(context) {
  const mixer = createMixer(context, { drive: 2.2 });
  stream(mixer, 0, cut, { filter: "lowpass", frequency: 400, level: 0.12, wet: 0 });
  stream(mixer, 0, cut, { filter: "highpass", frequency: 5200, level: 0.02, wet: 0 });
  sweep(mixer, tearing, cut - tearing - 0.08, { from: 200, to: 7000, level: 0.1 });
  noiseHit(mixer, cut, { seconds: 0.3, filter: "lowpass", frequency: 230, level: 2.4 });
  noiseHit(mixer, cut, { seconds: 0.09, frequency: 1700, resonance: 0.7, level: 1.2 });
  for (let index = 0; cut + index / 16 < duration - 0.2; index += 1)
    noiseHit(mixer, cut + index / 16, { seconds: 0.028, frequency: 1700, level: 0.2, seed: 60 + (index % 7) });
}

import { createStage } from "./stage.js";

const tailSeconds = 4;
const sampleRate = 48000;

async function send(path, body) {
  const response = await fetch(path, { method: "POST", body });
  if (!response.ok) throw new Error(`${path} answered ${response.status}`);
}

function reportFailure(reason) {
  return fetch("/failure", {
    method: "POST",
    body: String(reason?.stack ?? reason),
  });
}

function requirePositiveNumbers(film) {
  for (const name of ["width", "height", "fps", "duration"]) {
    if (!(film[name] > 0))
      throw new Error(`film.${name} must be a positive number`);
  }
}

function requireWholeFrames(film) {
  const frameCount = film.duration * film.fps;
  if (Math.abs(frameCount - Math.round(frameCount)) > 1e-6)
    throw new Error(
      `film.duration must hold a whole number of frames, not ${frameCount}`,
    );
}

function requireCutsInside({ cuts = [], duration }) {
  const outside = cuts.find((cut) => !(cut > 0 && cut < duration));
  if (outside !== undefined)
    throw new Error(`Cut ${outside} is outside the film`);
}

function validateFilm(film) {
  requirePositiveNumbers(film);
  requireWholeFrames(film);
  requireCutsInside(film);
}

function wrapTail(interleaved, samples, channel, frameCount) {
  for (let index = frameCount; index < samples.length; index += 1)
    interleaved[((index - frameCount) % frameCount) * 2 + channel] +=
      samples[index];
}

function interleave(buffer, film) {
  const frameCount = Math.round(film.duration * sampleRate);
  const interleaved = new Float32Array(frameCount * 2);
  for (const channel of [0, 1]) {
    const samples = buffer.getChannelData(channel);
    for (let index = 0; index < frameCount; index += 1)
      interleaved[index * 2 + channel] = samples[index];
    if (film.loop) wrapTail(interleaved, samples, channel, frameCount);
  }
  return interleaved;
}

function reportSoundProgress(context) {
  const seconds = Math.floor(context.length / context.sampleRate);
  for (let second = 1; second < seconds; second += 1) {
    context.suspend(second).then(() => {
      context.resume();
      return send("/progress", "");
    });
  }
}

async function renderScore(film) {
  const { score } = await import("/project/score.js");
  const context = new OfflineAudioContext(
    2,
    Math.round((film.duration + tailSeconds) * sampleRate),
    sampleRate,
  );
  await score(context, film);
  reportSoundProgress(context);
  await send("/score", interleave(await context.startRendering(), film));
}

function evenPixels(length) {
  return Math.round(length / 2) * 2;
}

function planFilm(film, scale) {
  const { fps, duration, loop = false, cuts = [], hits = [] } = film;
  return {
    width: evenPixels(film.width * scale),
    height: evenPixels(film.height * scale),
    totalFrames: Math.round(duration * fps),
    fps,
    duration,
    loop,
    cuts,
    hits,
  };
}

async function requestFrames(plan) {
  const response = await fetch("/plan", {
    method: "POST",
    body: JSON.stringify(plan),
  });
  return response.json();
}

async function drawFrames(createFilm, stage, frames, samplesAt) {
  if (frames.length === 0) return;
  const draw = await createFilm(stage.shot);
  let sending = Promise.resolve();
  for (const frame of frames) {
    const pixels = stage.drawFrame(draw, frame, samplesAt(frame));
    await sending;
    sending = send("/frame", pixels);
  }
  await sending;
}

async function run() {
  const request = await (await fetch("/request")).json();
  const { film, createFilm } = await import("/project/film.js");
  validateFilm(film);
  const plan = planFilm(film, request.scale);
  const stage = createStage(film, plan.width, plan.height);
  const frames = await requestFrames({
    ...plan,
    graphicsName: stage.graphicsName,
  });
  const sound = request.score ? renderScore(film) : undefined;
  const samplesAt = (frame) =>
    request.samples ??
    (typeof film.samples === "function" ? film.samples(frame / film.fps) : film.samples) ??
    32;
  await drawFrames(createFilm, stage, frames, samplesAt);
  await sound;
  await send("/finished", "");
}

const originalConsoleError = console.error;
console.error = (...parts) => {
  originalConsoleError(...parts);
  reportFailure(parts.map(String).join(" "));
};
addEventListener("error", (event) =>
  reportFailure(event.error ?? event.message),
);
addEventListener("unhandledrejection", (event) => reportFailure(event.reason));
run().catch(reportFailure);

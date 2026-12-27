import * as THREE from "three";

export function drawPixelText(
  context,
  text,
  x,
  y,
  size,
  color,
  { align = "left", family = "Menlo, monospace" } = {},
) {
  context.font = `700 ${size}px ${family}`;
  context.textAlign = align;
  context.textBaseline = "alphabetic";
  context.fillStyle = color;
  context.fillText(text, x, y);
}

export function hardenText(context, width, height) {
  const image = context.getImageData(0, 0, width, height);
  for (let index = 3; index < image.data.length; index += 4)
    image.data[index] = image.data[index] > 105 ? 255 : 0;
  context.putImageData(image, 0, 0);
}

export function createStamp(describe, { width = 640, height = 360, size = 19 } = {}) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  const texture = new THREE.CanvasTexture(canvas);
  texture.magFilter = THREE.NearestFilter;
  texture.minFilter = THREE.LinearFilter;
  texture.generateMipmaps = false;
  const margin = 42;
  let shown;
  const write = (text, x, y, align) => {
    for (const [dx, dy] of [
      [-1, 0],
      [1, 0],
      [0, -1],
      [0, 1],
      [1, 1],
      [2, 2],
    ])
      drawPixelText(context, text, x + dx, y + dy, size, "#101014", { align });
    drawPixelText(context, text, x, y, size, "#f4f4ee", { align });
  };
  return (time) => {
    const { lines = [], mode = "SP" } = describe(time);
    const recording = Math.floor(time * 1.5) % 2 === 0;
    const state = JSON.stringify([lines, mode, recording]);
    if (state === shown) return texture;
    shown = state;
    context.clearRect(0, 0, width, height);
    lines.forEach((line, index) =>
      write(line, margin, height - 37 - (lines.length - 1 - index) * (size + 4)),
    );
    write(mode, width - margin, 52, "right");
    if (recording) {
      write("REC", margin + 18, 52);
      context.fillStyle = "#ff3322";
      context.beginPath();
      context.arc(margin + 6, 45, 6, 0, 7);
      context.fill();
    }
    hardenText(context, width, height);
    texture.needsUpdate = true;
    return texture;
  };
}

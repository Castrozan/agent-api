import numpy as np
from scipy import ndimage

from media_handwriting.words import HandwritingError

LONG_SIDE = 1800
THINNEST_LINE = 3.4
MATERIALS = {
    "chalk": {"width": 0.066, "colour": (222, 219, 209), "cover": 0.84},
    "paint": {"width": 0.135, "colour": (112, 26, 27), "cover": 0.95},
    "felt": {"width": 0.078, "colour": (24, 24, 30), "cover": 0.93},
    "marker": {"width": 0.06, "colour": (28, 28, 34), "cover": 0.92},
}


def surface_transform(corners, width, height):
    flat = [(0, 0), (width, 0), (width, height), (0, height)]
    rows, values = [], []
    for (x, y), (u, v) in zip(corners, flat):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        values += [u, v]
    try:
        return np.append(np.linalg.solve(np.array(rows, float), values), 1).reshape(3, 3)
    except np.linalg.LinAlgError:
        raise HandwritingError("The four corners do not enclose a surface.") from None


def surface_size(corners):
    points = np.array(corners, float)
    sides = np.hypot(*(np.roll(points, -1, 0) - points).T)
    width, height = max(sides[0], sides[2]), max(sides[1], sides[3])
    scale = LONG_SIDE / max(width, height, 1)
    return max(8, round(width * scale)), max(8, round(height * scale))


def price_scales(spans, prices, width, height, random):
    prices = np.array(prices)
    names = max((~prices).sum(), 1)
    share = np.where(prices, 0.6 / max(prices.sum(), 1), min(0.27, 0.54 / names))
    scales = np.minimum(0.86 * width / spans[:, 0], share * height / spans[:, 1])
    scales *= random.uniform(0.96, 1.0, len(spans))
    return scales * min(1.12, 0.88 * height / (scales * spans[:, 1]).sum())


def lay_out(lines, width, height, random, prices=None):
    boxes = [np.concatenate(line) for line in lines]
    spans = np.array([np.ptp(box, axis=0) for box in boxes])
    usual = min(0.84 * width / np.median(spans[:, 0]), 0.62 * height / spans[:, 1].sum())
    scales = [min(usual * random.uniform(0.94, 1.12), 0.86 * width / span[0]) for span in spans]
    if prices:
        scales = np.minimum(price_scales(spans, prices, width, height, random), 0.92 * width / spans[:, 0])
    gap = (height - sum(s * span[1] for s, span in zip(scales, spans))) / (len(lines) + 1)
    y, placed = gap, []
    for line, box, span, scale in zip(lines, boxes, spans, scales):
        spare = width - span[0] * scale
        x = spare * random.uniform(0.3, 0.55)
        slope = random.uniform(-0.05, 0.02) * min(1, 0.6 * gap / (0.05 * width + 1))
        for stroke in line:
            points = (stroke - box.min(0)) * scale
            points[:, 1] += points[:, 0] * slope
            placed.append(points + [x, y])
        y += span[1] * scale + gap
    heights = [s * span[1] for s, span in zip(scales, spans)]
    return placed, float(max(heights) if prices else np.median(heights))


def noise(random, shape, blur):
    field = ndimage.gaussian_filter(random.standard_normal(shape), blur)
    return field / field.std()


def press_stroke(pressure, points, width, random, chisel=False):
    steps = np.hypot(*np.diff(points, axis=0).T)
    points = points[np.r_[True, steps > 0]]
    if len(points) < 2:
        points = np.array([points[0], points[0] + [width * 0.4, width * 0.1]])
    length = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
    along = np.arange(0, length[-1] + 1, 1.0)
    path = np.stack([np.interp(along, length, points[:, axis]) for axis in (0, 1)], 1)
    path = ndimage.gaussian_filter1d(path, width * 0.22, axis=0, mode="nearest")
    angle = np.arctan2(*np.gradient(path, axis=0).T[::-1])
    drift = ndimage.gaussian_filter1d(random.standard_normal(len(along) + 200), 35)[100:-100]
    drift /= max(drift.std(), 1e-6)
    ending = np.clip((length[-1] - along) / min(width * 2, length[-1] * 0.3 + 1), 0, 1)
    force = (1 + 0.22 * np.sin(angle) + 0.16 * drift) * (0.45 + 0.55 * ending)
    widths = width * (1 + 0.18 * np.abs(np.sin(angle - 0.6)) + 0.08 * drift) * (0.7 + 0.3 * ending)
    if chisel:
        widths = width * (0.5 + 0.75 * np.abs(np.sin(angle + 0.75)) + 0.06 * drift)
        force = 1 + 0.12 * drift
    rows, columns = pressure.shape
    for (x, y), push, wide in zip(path[::2], force[::2], widths[::2]):
        reach = int(wide) + 2
        top, left = max(int(y) - reach, 0), max(int(x) - reach, 0)
        bottom, right = min(int(y) + reach + 1, rows), min(int(x) + reach + 1, columns)
        if top >= bottom or left >= right:
            continue
        down, across = np.mgrid[top:bottom, left:right]
        distance = np.hypot(across - x, down - y) / (wide / 2)
        touch = push * np.clip(1.25 - 0.9 * distance**4, 0, 1.1)
        area = pressure[top:bottom, left:right]
        np.maximum(area, touch, out=area)


def ink_layer(strokes, shape, material, width, random):
    pressure = np.zeros(shape)
    for stroke in strokes:
        press_stroke(pressure, stroke, width, random, material == "felt")
    if material == "chalk":
        tooth = 0.75 * noise(random, shape, 1.5) + 0.45 * noise(random, shape, 4)
        ink = np.clip((pressure * 1.75 - 0.95 - 0.55 * tooth) * 1.7, 0, 1) * (pressure > 0.05)
        return ink * MATERIALS[material]["cover"] + 0.22 * ndimage.gaussian_filter(ink, width * 0.8)
    if material == "paint":
        bristles = noise(random, shape, (0.8, 14)) * 0.6 + noise(random, shape, 3) * 0.5
        worn = np.clip(noise(random, shape, 22) - 1.1, 0, 1) * np.clip(noise(random, shape, 2.5) + 0.6, 0, 1)
        ink = np.clip((pressure * 2.2 - 0.75 - 0.4 * bristles) * 1.7, 0, 1) * (1 - np.clip(worn * 2, 0, 0.9))
        return ink * MATERIALS[material]["cover"]
    edge = 0.06 * noise(random, shape, 2)
    return np.clip((pressure * 2.4 - 0.7 - edge) * 2.5, 0, 1) * MATERIALS[material]["cover"]


def write_on(picture, corners, lines, material, colour, random, prices=None):
    width, height = surface_size(corners)
    strokes, letter = lay_out(lines, width, height, random, prices)
    shrink = LONG_SIDE / max(np.ptp(np.array(corners, float), axis=0).max(), 1)
    line = max(letter * MATERIALS[material]["width"], THINNEST_LINE * shrink)
    ink = ink_layer(strokes, (height, width), material, line, random)
    rows, columns = picture.shape[:2]
    down, across = np.mgrid[0:rows, 0:columns].astype(float)
    grid = np.stack([across, down, np.ones_like(across)]).reshape(3, -1)
    u, v, w = surface_transform(corners, width, height) @ grid
    ink = ndimage.gaussian_filter(ink, 0.5 * shrink)
    with np.errstate(divide="ignore", invalid="ignore"):
        where = np.nan_to_num(np.stack([v / w, u / w]), nan=-1, posinf=-1, neginf=-1)
    where[:, w <= 0] = -1
    cover = ndimage.map_coordinates(ink, where, order=1, cval=0).reshape(rows, columns, 1)
    light = ndimage.gaussian_filter(picture.mean(-1), 25)
    inside = (where[0] >= 0) & (where[0] < height) & (where[1] >= 0) & (where[1] < width)
    usual = np.median(light.reshape(-1)[inside]) if inside.any() else 128
    shade = np.clip((light / max(usual, 1)) ** 0.5, 0.6, 1.25)[..., None]
    paint = np.array(colour or MATERIALS[material]["colour"], float) * shade
    grain = picture - ndimage.gaussian_filter(picture, (1.2, 1.2, 0))
    return np.clip(picture * (1 - cover) + (paint + grain * 0.8) * cover, 0, 255).astype("uint8")

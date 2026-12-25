import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kit import (
    BRASS,
    area_light,
    blink,
    box,
    camera,
    city,
    clear_scene,
    dot,
    material,
    move,
    walk,
    wood,
)
from picture import deliver

scene = clear_scene()
box("desk", (6, 3, 0.1), (0, 0, -0.05), wood("walnut", (0.05, 0.02, 0.01), (0.2, 0.09, 0.035)), 0.01)
box("book", (0.7, 0.5, 0.09), (0.75, 0.35, 0.045), material("cloth", (0.03, 0.09, 0.11), 0.7, bump=0.3), 0.012)
box("plate", (0.24, 0.012, 0.03), (0.75, 0.096, 0.05), material("brass", BRASS, 0.25, 1.0), 0.003)
city()
area_light("lamp", (1.4, -0.6, 1.8), (0.2, 0, 0), 60, 0.5, (1.0, 0.62, 0.3))
area_light("window", (-2.2, 1.4, 1.6), (0, 0, 0.1), 45, 1.6, (0.35, 0.55, 1.0))
hero = dot((-1.1, -0.1, 0), 0.1)
walk(hero, 8, 68, (-1.1, -0.1, 0), (0.1, -0.1, 0))
blink(hero["eyes"], 80)
view, aim, sharp = camera((-0.9, -1.9, 0.42), (-0.6, 0, 0.16), 45, (-0.9, -0.1, 0.13), 2.4)
move(view, "location", (0, (-0.9, -1.9, 0.42)), (96, (-0.1, -1.5, 0.3)))
move(aim, "location", (0, (-0.6, 0, 0.16)), (96, (0.12, 0, 0.17)))
move(sharp, "location", (8, (-1.0, -0.1, 0.13)), (68, (0.1, -0.1, 0.13)))
deliver(scene)

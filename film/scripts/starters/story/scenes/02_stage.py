import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kit import BRASS, area_light, blink, box, camera, clear_scene, dot, lettering, material, move, squash
from picture import deliver

FONT = next(Path(__file__).resolve().parent.parent.glob("*.ttf"))
scene = clear_scene()
box("floor", (14, 10, 0.1), (0, 0, -0.05), material("lacquer", (0.006, 0.012, 0.03), 0.16), 0)
gold = material("gold", BRASS, 0.3, 1.0, variation=0.12)
word = lettering("word", "THE POINT", 0.62, (-0.16, 0.2, 1.9), gold, FONT, depth=0.06)
move(word, "location", (0, (-0.16, 0.2, 1.9)), (14, (-0.16, 0.2, 1.9)), (24, (-0.16, 0.2, 0.24)))
area_light("key", (-1.8, -2.4, 2.6), (0, 0, 0.3), 190, 1.4, (1.0, 0.72, 0.42))
area_light("rim", (2.2, 2.2, 1.8), (0, 0, 0.3), 150, 1.0, (0.3, 0.55, 1.0))
hero = dot((1.32, 0.1, 0), 0.085)
move(hero["root"], "location", (24, (1.32, 0.1, 0)), (30, (1.32, 0.1, 0.16)), (36, (1.32, 0.1, 0)))
squash(hero, 36)
blink(hero["eyes"], 52)
view, aim, sharp = camera((0.3, -4.2, 0.62), (0, 0, 0.3), 50, (0, 0.1, 0.25), 4.0)
move(view, "location", (0, (0.3, -4.2, 0.62)), (72, (0.1, -3.7, 0.5)))
deliver(scene)

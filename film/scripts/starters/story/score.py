import sys

from sound import (
    bass,
    boing,
    brush,
    drum,
    finish,
    pip,
    put,
    second,
    slam,
    step_taps,
    strings,
    vibe,
    whoosh,
)

BEAT = 0.5
for beat, note in enumerate((38, 41, 45, 44, 38, 41, 45, 47)):
    put("music", beat * BEAT, bass(note), 0.4, -0.05, 0.08)
    put("music", (beat + 0.5) * BEAT, brush(), 0.12, 0.3, 0.1)
for beat, note in ((0, 65), (2, 69), (4, 72), (6, 76)):
    put("music", beat * BEAT, vibe(note), 0.12, 0.2, 0.4)
step_taps("01_arrival", range(12, 68, 7), 0.24, -0.1)
pip(second("01_arrival", 80), 84)

landing = second("02_stage", 24)
put("effects", landing - 0.4, whoosh(0.4, 300, 2600), 0.3)
slam(landing, 0.9, 170)
boing(second("02_stage", 36), 0.16, 0.3)
put("music", landing, strings((50, 57, 62, 65), 2.0), 0.3, 0, 0.3)
put("music", landing, drum(90, 41, 0.9, 5), 0.4, 0, 0.3)
finish(sys.argv[1])

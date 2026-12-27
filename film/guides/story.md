### Story films

Tell one small absurd or human story in a real place, with a character the viewer follows. The subject is how the story
happens, never a list over a background. Give the character a want, an obstacle and a last joke. Light real materials
with one warm source against one cool source, and keep the eye on what is brightest.

### Working order

Work in this order: 1) read the subject's real material, so every claim on screen is true; 2) write the shot list; 3)
run `media-film new PROJECT --style story` and read its files, which show the whole contract; 4) build one scene at a
time, draw a few frames with `draw --scene NAME --frames 40:44`, and look at them before the next; 5) look at every
scene with `look`; 6) draw the whole film; 7) write the narration in `film.json`, run `speak`, write `score.py`; 8) run
`cut` and `check`, then look at frames taken from the delivered film.

### Drawing

Drawing needs an NVIDIA or Apple graphics card. Budget about two to four seconds a picture at the default quality on a
small card, so a minute of film takes about an hour. Submit a whole film as a compute job or a background process, never
inside a waiting call. Only one renderer fits on a small card: stop the others first. Redraw only the scenes that
changed. The defaults are 16 samples at 75 percent size, then denoised and enlarged; raise the samples only when still
surfaces shimmer between neighbouring frames.

The first drawing on a Mac stays silent for several minutes while the system compiles shaders; never stop it then.

### Scenes

Each file in `scenes/` builds its own world and ends with `deliver(scene)`. `kit.py` holds materials, lights, the camera
with focus, lettering and the walking dot. Key every movement to a frame. Move the camera slowly in every shot, pull
focus to the subject, and land each cut where the eye already is. Check continuity at each cut: position, direction,
light and props must agree.

### Weather, cloth and steam

- `cloth.py`: `cloth(name, width, height, at, surface, frames)` hangs a simulated sheet, `wind(keys)` blows it toward +Y,
  and `settle()` bakes it once every sheet and wind exists. Start shots with cloth at frame 49 and simulate from frame 1,
  so it hangs naturally before the first picture. Strength 200 to 400 is a breeze; 5000 to 12000 is a gust.
- `steam.py`: `steam(name, at, width, height, frames)` rises from `at`. Start it a few centimetres above the food, or it
  greys dark things standing in it.
- `rain.py`: `rain(name, low, high, frames)` fills a box with falling drops; keep the box clear of roofed places.
  Pass the camera positions as `lens`, so no drop crosses the lens and whitens a frame.
  `ripples(surface, frames)` adds drop rings to a wet material. `splashes(name, low, high, frames)`
  scatters bursts where it lands. Rain shows only when a light stands behind or beside it.
- `wear.py`: `aged(surface, amount)` stains a clean material and dirties its corners; critics read clean surfaces as toys.
  `handheld((view, aim), frames, rate)` gives the camera a hand's sway.
- Keep gust, light and rain numbers in one data file that both the scenes and `score.py` import, and take each effect's
  timing, size and loudness from it.

### Sound

A promotional film needs a voice, music and effects. Time each spoken line inside its shot and leave air after it. Music
drops under the voice by itself. Give every visible contact a sound.

Use recordings for real materials: filtered noise sounds like static, never like paper, cloth or water. Put
public-domain recordings in `foley/KIND/*.wav` as 48 kHz 16-bit mono and play them with `recorded(KIND, ...)`. Check
that each source page says CC0 or public domain. For a crowd of objects, play a few loud separate sounds over quiet
ones, because many overlapping copies blur back into static.

The voice is local and free. Use a paid voice only inside a budget the user has authorized.
